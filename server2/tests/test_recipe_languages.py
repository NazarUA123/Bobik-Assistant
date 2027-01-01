"""Recipe generation keeps the mobile JSON contract across reply languages."""
import asyncio
import json
from pathlib import Path
import sys

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import recipes
from backend.bobik_knowledge import language_instruction, resolve_reply_language


UK_RECIPE = {
    'title': 'Рис з овочами', 'servings': 2,
    'ingredients': ['160 г рису', '1 морква', '400 мл води'],
    'steps': ['Наріж моркву.', 'Вари з рисом протягом 18 хвилин.'],
}
ES_RECIPE = {
    'title': 'Arroz con verduras', 'servings': 2,
    'ingredients': ['160 g de arroz', '1 zanahoria', '400 ml de agua'],
    'steps': ['Corta la zanahoria.', 'Cuece con el arroz durante 18 minutos.'],
}


class RecordingProvider:
    def __init__(self, output=None):
        self.config = {'max_tokens': 256, 'timeout': 120}
        self.output = json.dumps(UK_RECIPE, ensure_ascii=False) if output is None else output
        self.calls = []

    async def stream(self, messages, model):
        self.calls.append((messages, model, self.config.copy()))
        yield self.output


def command(provider, text='crea una receta de arroz', **kwargs):
    def choose(task):
        assert task == 'conversation'
        return provider, 'existing-model'
    return asyncio.run(recipes.interpret_recipe_command(text, choose=choose, **kwargs))


@pytest.mark.parametrize('language,text,history', [
    ('es', 'crea una receta de arroz', ()),
    ('uk', 'crea una receta de arroz', ()),
    ('es', 'Створи рецепт рису з овочами', ()),
    ('uk', 'Створи рецепт рису з овочами', ()),
    ('auto', 'Створи рецепт рису з овочами', ()),
    ('auto', 'crea una receta de arroz', ({'role': 'user', 'content': 'Привіт'},)),
    ('auto', 'crea una receta de tofu', ({'role': 'user', 'content': 'Please help'},)),
])
def test_generation_receives_reply_language_in_system_and_preserves_json(language, text, history):
    expected_recipe = UK_RECIPE if resolve_reply_language(language, text, history) == 'uk' else ES_RECIPE
    provider = RecordingProvider(json.dumps(expected_recipe, ensure_ascii=False))
    result = command(provider, text, language=language, history=history)
    messages, model, config = provider.calls[0]
    assert model == 'existing-model'
    assert messages[0]['role'] == 'system'
    assert messages[0]['content'].endswith(language_instruction(language, text, history))
    assert 'en español según la petición' not in messages[0]['content']
    assert 'claves JSON title, servings, ingredients y steps en inglés' in messages[0]['content']
    assert messages[-1] == {'role': 'user', 'content': text}
    assert [m for m in messages if m['role'] == 'system'] == [messages[0]]
    assert config['max_tokens'] == 1400
    assert provider.config == {'max_tokens': 256, 'timeout': 120}
    assert result['action']['type'] == 'recipe'
    assert set(result['action']['recipe']) == {'id', *expected_recipe}
    assert {key: result['action']['recipe'][key] for key in expected_recipe} == expected_recipe


def test_omitting_language_uses_spanish_and_keeps_existing_signature():
    provider = RecordingProvider(json.dumps(ES_RECIPE))
    result = command(provider)
    assert provider.calls[0][0][0]['content'].endswith(language_instruction('es', 'crea una receta de arroz'))
    assert result['reply'].startswith('He preparado la receta')


@pytest.mark.parametrize('language,text,expected', [
    ('uk', 'crea una receta de arroz', 'Рецепт'),
    ('es', 'Створи рецепт рису з овочами', 'He preparado'),
    ('auto', 'Створи рецепт рису з овочами', 'Рецепт'),
    ('auto', 'crea una receta de arroz', 'He preparado'),
])
def test_generation_confirmation_follows_selected_language(language, text, expected):
    recipe = UK_RECIPE if resolve_reply_language(language, text) == 'uk' else ES_RECIPE
    assert command(RecordingProvider(json.dumps(recipe, ensure_ascii=False)), text, language=language)['reply'].startswith(expected)


def test_english_generated_recipe_is_not_returned_to_client_or_saved():
    english = {'title': 'Rice with vegetables', 'servings': 2,
               'ingredients': ['160 g rice', '400 ml water'],
               'steps': ['Chop the carrot.', 'Cook the rice for eighteen minutes.']}
    result = command(RecordingProvider(json.dumps(english)), language='es')
    assert 'action' not in result
    assert 'no he guardado' in result['reply']


def test_invalid_uk_recipe_does_not_claim_it_was_saved():
    result = command(RecordingProvider('{}'), language='uk')
    assert 'action' not in result
    assert 'жодного рецепта не збережено' in result['reply']


def test_offline_uk_recipe_does_not_claim_it_was_saved():
    def choose(task):
        raise httpx.ConnectError('offline')
    result = asyncio.run(recipes.interpret_recipe_command('crea una receta de arroz', choose=choose, language='uk'))
    assert 'action' not in result
    assert 'жодного рецепта не збережено' in result['reply']
