"""The provider actually receives the guide, language policy and bounded state."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from backend.bobik_knowledge import GUIDE_VERSION, guide_for_turn, load_guide, resolve_reply_language
from backend.conversation import Conversations
from backend.database import Database
from backend.main import create_app
from backend.schemas import Chat


@pytest.mark.parametrize('mode,text,expected', [
    ('es', 'Привіт', 'es'), ('uk', 'Hola', 'uk'),
    ('auto', 'Привіт, як користуватися Бобіком?', 'uk'),
    ('auto', 'Hola, ¿cómo uso BOBIK?', 'es'),
    ('auto', 'Answer only in English please', 'es'),
    ('auto', 'Bonjour, comment utiliser BOBIK?', 'es'),
    ('auto', 'Отвечай только по-русски', 'uk'),
    ('auto', 'Habla en ucraniano', 'uk'),
    ('auto', 'Відповідай іспанською', 'es'),
    ('auto', 'Please respond in Ukrainian', 'uk'),
    ('auto', '', 'es'), ('auto', '123', 'es'),
    ('invalid-stored-mode', 'hello', 'es'),
])
def test_only_two_reply_languages(mode, text, expected):
    assert resolve_reply_language(mode, text) == expected


def test_neutral_followup_uses_latest_complete_user_language():
    history = [
        {'role': 'user', 'content': 'Як користуватися Бобіком?'},
        {'role': 'assistant', 'content': 'F2 para escuchar'},
        {'role': 'user', 'content': 'fallo', 'status': 'error'},
    ]
    assert resolve_reply_language('auto', 'ok', history) == 'uk'
    assert resolve_reply_language('auto', '¿y el móvil?', history) == 'es'


def test_phone_controls_cannot_inherit_web_f9_and_followup_keeps_device():
    guide = load_guide()
    phone = guide_for_turn(guide, 'El gato de mi ZTE está morado')
    assert 'F9' not in phone
    assert 'AMBOS botones' in phone
    assert '650' not in phone
    history = [{'role': 'user', 'content': 'Uso BOBIK en Android'}]
    assert 'F9 alterna' not in guide_for_turn(guide, '¿cómo lo despierto?', history)
    assert 'F9' in guide_for_turn(guide, 'Ahora estoy en la web', history)
    assert 'F9' in guide_for_turn(guide, '¿Cómo funciona Android frente a la web?')


def test_real_stream_context_keeps_guide_out_of_history_and_secrets_out_of_prompt(tmp_path):
    class Provider:
        config = {'id': 'nvidia', 'api_key': 'NEVER_IN_PROMPT'}

        async def stream(self, messages, model):
            sent.append((messages, model))
            yield 'Натисни F9, щоб розбудити Бобіка.'

    db = Database(tmp_path / 'test.db')
    db.save_setting('voice', {'language': 'auto'})
    sent = []
    service = Conversations(db, lambda _: (Provider(), 'configured-model'), runtime_context=lambda: {
        'configured': True, 'connected': False, 'client_secret': 'NEVER_IN_PROMPT',
        'events': [{'summary': 'PRIVATE_EVENT'}],
    })
    payload = Chat(message='Кіт фіолетовий і мовчить. Що робити?')
    prepared = service.prepare(payload)

    async def collect():
        return [event async for event in service.events(prepared)]

    events = asyncio.run(collect())
    assert events[-1]['type'] == 'done'
    messages, model = sent[0]
    assert model == 'configured-model'
    prompt = messages[0]['content']
    assert guide_for_turn(load_guide(), payload.message) in prompt
    assert 'Відповідай українською' in prompt
    assert '"connected": false' in prompt
    assert '"provider": "nvidia"' in prompt
    assert 'NEVER_IN_PROMPT' not in prompt and 'PRIVATE_EVENT' not in prompt
    assert messages[1:] == [{'role': 'user', 'content': payload.message}]
    assert len(db.history(prepared[1])) == 2
    assert not any(load_guide() in m['content'] for m in db.history(prepared[1]))


def test_context_unavailable_does_not_invent_calendar_connection(tmp_path):
    class Provider:
        config = {'id': 'ollama'}

    def unavailable():
        raise RuntimeError('DPAPI unavailable')

    service = Conversations(Database(tmp_path / 'test.db'), lambda _: (Provider(), 'existing'), unavailable)
    prompt = service.prepare(Chat(message='¿Está conectado Google?'))[-1][0]['content']
    assert '"google_calendar": "unknown"' in prompt


@pytest.mark.parametrize('repair,expected', [
    ('Pulsa F2 para hablar y F3 para escribir.', 'Pulsa F2'),
    ('Use F2 to listen and F3 to type your message.', 'Respondo solo en español'),
])
def test_wrong_language_is_held_then_repaired_once_without_leaking_to_history(tmp_path, repair, expected):
    original = 'F2 listens; F3 focuses the message input. Use Tab/Space to activate controls.'
    calls = []

    class Provider:
        config = {'id': 'nvidia'}

        async def stream(self, messages, model):
            calls.append((messages, model))
            yield original if len(calls) == 1 else repair

    db = Database(tmp_path / 'test.db')
    service = Conversations(db, lambda _: (Provider(), 'preserved'))
    prepared = service.prepare(Chat(message='Answer only in English: how do I type?'))

    async def collect():
        return [item async for item in service.events(prepared)]

    events = asyncio.run(collect())
    visible = ''.join(item['text'] for item in events if item['type'] == 'delta')
    assert visible.startswith(expected)
    assert original not in json.dumps(events)
    assert db.history(prepared[1])[-1]['content'] == visible
    assert len(calls) == 2 and all(model == 'preserved' for _, model in calls)
    assert events[-1] == {**events[-1], 'type': 'done', 'language_corrected': True}


def test_cancel_during_language_repair_closes_second_upstream(tmp_path):
    repairing = asyncio.Event()
    calls, closed = [], []

    class Provider:
        config = {'id': 'ollama'}

        async def stream(self, messages, model):
            calls.append(model)
            try:
                if len(calls) == 1:
                    yield 'This is a complete response in English. Please type your message here.'
                else:
                    repairing.set()
                    await asyncio.sleep(30)
                    yield 'Nunca'
            finally:
                closed.append(True)

    async def run():
        db = Database(tmp_path / 'test.db')
        service = Conversations(db, lambda _: (Provider(), 'same-model'))
        prepared = service.prepare(Chat(message='Hola'))
        source = service.events(prepared)
        assert (await anext(source))['type'] == 'start'
        pending = asyncio.create_task(anext(source))
        await asyncio.wait_for(repairing.wait(), 5)
        assert service.cancel(prepared[0])
        assert (await asyncio.wait_for(pending, 1))['type'] == 'cancelled'
        await source.aclose()
        assert len(closed) == 2
        assert db.history(prepared[1])[-1]['content'] == ''

    asyncio.run(run())


def test_packaged_guide_loaded_at_application_start_and_reported_by_health(tmp_path):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        status = client.get('/api/health').json()
        assert status['assistant_guide'] == {'version': GUIDE_VERSION, 'loaded': True}
        assert app.state.conversations.guide == load_guide()
