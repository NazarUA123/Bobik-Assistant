"""Product state answers must not let a model invent account or device features."""
import asyncio

import pytest

from backend.bobik_knowledge import factual_reply
from backend.conversation import Conversations
from backend.database import Database
from backend.reply_language import reply_language_allowed
from backend.schemas import Chat


STATE = {'provider': 'nvidia', 'model': 'nvidia/nemotron-3.5-lightning-30b-a3b',
         'google_calendar': {'configured': False, 'connected': False}}


@pytest.mark.parametrize('language,message', [
    ('es', '¿Cuál es el identificador exacto de tu modelo y puedes implementar cambios?'),
    ('uk', 'Який ідентифікатор твоєї моделі?'),
    ('es', '¿Está conectada mi cuenta de Google Calendar y puedes crear citas?'),
    ('uk', 'Чи підключено Google Calendar і чи можеш створювати події?'),
    ('es', '¿Mis recetas guardadas en Android aparecen automáticamente en la web del PC?'),
    ('uk', 'Чи синхронізуються рецепти Android з вебверсією на PC автоматично?'),
])
def test_fixed_facts_use_allowed_language_and_do_not_need_provider(tmp_path, language, message):
    class Provider:
        config = {'id': STATE['provider']}

        async def stream(self, messages, model):
            raise AssertionError('Fixed product facts must not be rewritten by a model')
            yield

    db = Database(tmp_path / 'facts.db')
    db.save_setting('voice', {'language': language})
    service = Conversations(db, lambda _: (Provider(), STATE['model']), lambda: STATE['google_calendar'])
    prepared = service.prepare(Chat(message=message))

    async def collect():
        return [event async for event in service.events(prepared)]

    events = asyncio.run(collect())
    assert events[-1]['type'] == 'done', events
    answer = ''.join(e['text'] for e in events if e['type'] == 'delta')
    assert answer == factual_reply(message, STATE, language)
    assert reply_language_allowed(answer, language)
    assert db.history(prepared[1])[-1]['content'] == answer


@pytest.mark.parametrize('status,fragment', [
    ({'configured': True, 'connected': True}, 'está conectado ahora'),
    ({'configured': True, 'connected': False}, 'no está conectado ahora'),
    ('unknown', 'No he podido comprobar'),
    (None, 'No he podido comprobar'),
    ({'configured': True}, 'No he podido comprobar'),
])
def test_calendar_reports_observed_state_or_unknown(status, fragment):
    answer = factual_reply('¿Está conectado Google Calendar?', {**STATE, 'google_calendar': status}, 'es')
    assert fragment in answer
    assert 'solo permite lectura' in answer
    assert 'No puedo crear ni modificar' in answer
    assert 'Android no se sincroniza' in answer


@pytest.mark.parametrize('message', ['Hola, ¿qué tal?', 'Cuéntame un cuento',
                                     '¿Qué modelo de coche me compro?',
                                     '¿Qué significa un calendario lunar?'])
def test_general_conversation_still_uses_model(message):
    assert factual_reply(message, STATE, 'es') is None


def test_sync_does_not_invent_export_or_transfer():
    answer = factual_reply('¿Las recetas Android aparecen en la web?', STATE, 'es')
    assert 'no tiene una función de transferencia ni exportación' in answer

