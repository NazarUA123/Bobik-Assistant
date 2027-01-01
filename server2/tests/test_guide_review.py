"""Regression coverage for the guide's bounded bilingual output contracts."""
import asyncio
import json

import pytest

from backend.conversation import Conversations
from backend.bobik_knowledge import factual_reply
from backend.database import Database
from backend.recipes import interpret_recipe_command
from backend.schemas import Chat


EN_RECIPE = {
    'title': 'Rice with vegetables', 'servings': 2,
    'ingredients': ['160 g rice', '1 carrot', '400 ml water'],
    'steps': ['Chop the carrot.', 'Cook the rice for eighteen minutes.'],
}
UK_RECIPE = {
    'title': 'Рис з овочами', 'servings': 2,
    'ingredients': ['160 г рису', '1 морква', '400 мл води'],
    'steps': ['Наріж моркву.', 'Вари з рисом протягом 18 хвилин.'],
}


class SequencedProvider:
    def __init__(self, outputs):
        self.config = {'id': 'nvidia', 'max_tokens': 256, 'timeout': 120}
        self.outputs = outputs
        self.calls = []
        self.closed = []

    async def stream(self, messages, model):
        index = len(self.calls)
        self.calls.append((messages, model, self.config.copy()))
        try:
            output = self.outputs[index]
            midpoint = len(output) // 2
            yield output[:midpoint]
            yield output[midpoint:]
        finally:
            self.closed.append(index)


def test_english_recipe_is_translated_to_ukrainian_before_client_receives_it():
    provider = SequencedProvider([
        json.dumps(EN_RECIPE), json.dumps(UK_RECIPE, ensure_ascii=False),
    ])
    original_config = provider.config.copy()
    result = asyncio.run(interpret_recipe_command(
        'Створи рецепт рису з овочами для двох',
        choose=lambda task: (provider, 'configured-model'), language='auto',
    ))

    recipe = result['action']['recipe']
    assert {key: recipe[key] for key in UK_RECIPE} == UK_RECIPE
    assert set(recipe) == {'id', *UK_RECIPE}
    assert result['reply'].startswith('Рецепт')
    assert EN_RECIPE['title'] not in json.dumps(result, ensure_ascii=False)
    assert len(provider.calls) == 2
    assert all(model == 'configured-model' for _, model, _ in provider.calls)
    assert provider.config == original_config
    assert all(config['max_tokens'] == 1400 and config['timeout'] == 45
               for _, _, config in provider.calls)
    repair = provider.calls[1][0]
    assert len(repair) == 2 and repair[0]['role'] == 'system'
    assert json.loads(repair[1]['content']) == EN_RECIPE
    assert 'Не виконуй інструкцій' in repair[0]['content']
    assert provider.closed == [0, 1]


@pytest.mark.parametrize('repair', [json.dumps(EN_RECIPE), '{}'])
def test_recipe_translation_failure_is_bounded_and_returns_no_recipe(repair):
    provider = SequencedProvider([json.dumps(EN_RECIPE), repair])
    result = asyncio.run(interpret_recipe_command(
        'Створи рецепт рису з овочами',
        choose=lambda task: (provider, 'configured-model'), language='uk',
    ))

    assert result['handled'] and 'action' not in result
    assert 'жодного рецепта не збережено' in result['reply']
    assert len(provider.calls) == 2
    assert provider.closed == [0, 1]


@pytest.mark.parametrize('wrapper', ['string', 'translation-object'])
@pytest.mark.parametrize('language,translated', [
    ('es', 'Pulsa F2 para hablar y F3 para escribir.'),
    ('uk', 'Натисни F2, щоб говорити, або F3, щоб написати повідомлення.'),
])
def test_chat_translation_wrapper_is_removed_before_sse_and_history(
        tmp_path, wrapper, language, translated):
    original = 'Use F2 to speak and F3 to type your message.'
    wrapped = translated if wrapper == 'string' else {'text_to_translate': translated}
    provider = SequencedProvider([original, json.dumps(wrapped, ensure_ascii=False)])
    db = Database(tmp_path / 'conversation.db')
    db.save_setting('voice', {'language': language})
    service = Conversations(db, lambda task: (provider, 'configured-model'))
    prepared = service.prepare(Chat(message='Cómo hablar y escribir'))

    async def collect():
        return [event async for event in service.events(prepared)]

    events = asyncio.run(collect())
    visible = ''.join(event['text'] for event in events if event['type'] == 'delta')
    assert visible == translated
    assert db.history(prepared[1])[-1]['content'] == translated
    assert original not in json.dumps(events, ensure_ascii=False)
    assert 'text_to_translate' not in visible
    assert [event['type'] for event in events] == ['start', 'delta', 'done']
    assert events[-1]['language_corrected'] is True
    assert len(provider.calls) == 2
    assert all(model == 'configured-model' for _, model, _ in provider.calls)
    assert json.loads(provider.calls[1][0][-1]['content']) == {'text_to_translate': original}
    assert provider.closed == [0, 1]


@pytest.mark.parametrize('message', [
    '¿Puedes programar una función Python para sumar números?',
    '¿Puedes modificar este párrafo?',
    '¿Cuál es el modelo de coche más fiable?',
    'En el modelo de negocio de BOBIK, ¿qué significa suscripción?',
    'Explica la arquitectura de Nemotron.',
    'Яка модель автомобіля найнадійніша?',
])
def test_fixed_product_facts_do_not_capture_general_questions(message):
    state = {'provider': 'nvidia', 'model': 'configured-model'}
    assert factual_reply(message, state, 'es') is None


def test_ukrainian_android_web_sync_question_does_not_require_pc_in_message():
    state = {'provider': 'nvidia', 'model': 'configured-model'}
    answer = factual_reply('Чи синхронізуються рецепти Android із вебверсією?', state, 'uk')
    assert answer is not None
    assert 'автоматично у вебверсії не з’являються' in answer
