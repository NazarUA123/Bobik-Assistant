import asyncio
import json
from pathlib import Path
import sys
from uuid import UUID

import pytest
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.assistant_actions import interpret_command
from backend.recipes import interpret_recipe_command, validate_recipe
from backend.providers import ProviderError


RECIPE = {'title': 'Arroz con verduras', 'servings': 2,
          'ingredients': ['160 g de arroz', '1 zanahoria', '400 ml de agua'],
          'steps': ['Corta la zanahoria.', 'Cuece con el arroz durante 18 minutos.']}


class FakeProvider:
    def __init__(self, output=None):
        self.config = {'max_tokens': 256, 'timeout': 120}
        self.output = json.dumps(RECIPE) if output is None else output
        self.calls = []

    async def stream(self, messages, model):
        self.calls.append((messages, model, self.config.copy()))
        yield self.output


def command(text, provider=None, history=()):
    def choose(task):
        assert task == 'conversation'
        assert provider is not None, 'Provider must not be called for local intents'
        return provider, 'test-model'
    return asyncio.run(interpret_recipe_command(text, choose=choose, history=history))


@pytest.mark.parametrize('text,kind,extra', [
    ('mis recetas', 'recipes', {}), ('muéstrame mis recetas', 'recipes', {}),
    ('qué recetas tengo guardadas', 'recipes', {}),
    ('abre la receta Arroz con verduras', 'recipe_open', {'name': 'arroz con verduras'}),
    ('abre la receta de Arroz con verduras', 'recipe_open', {'name': 'arroz con verduras'}),
    ('abre la receta segunda', 'recipe_open', {'index': 2}),
    ('abre la receta 3', 'recipe_open', {'index': 3}),
    ('siguiente paso', 'recipe_step', {'direction': 'next'}),
    ('paso anterior', 'recipe_step', {'direction': 'previous'}),
    ('repite este paso', 'recipe_step', {'direction': 'repeat'}),
    ('lee los ingredientes', 'recipe_step', {'direction': 'ingredients'}),
    ('empieza la receta', 'recipe_step', {'direction': 'start'}),
    ('ve al paso 2', 'recipe_step', {'direction': 'repeat', 'index': 2}),
])
def test_local_recipe_commands_do_not_generate(text, kind, extra):
    action = command(text)['action']
    assert action['type'] == kind
    assert all(action.get(k) == v for k, v in extra.items())


@pytest.mark.parametrize('text', ['crea una receta', 'hazme una receta', 'dame una receta'])
def test_asks_for_dish_without_calling_model(text):
    r = command(text)
    assert r['handled'] and 'action' not in r and 'ingredientes' in r['reply']


@pytest.mark.parametrize('text', [
    'No crees una receta de arroz', 'explícame cómo crear una receta',
    'busca en internet recetas de arroz', 'qué significa receta',
    'sin huevo', 'para cuatro', 'hola', 'siguiente semana voy a Madrid',
])
def test_other_requests_and_unscoped_followups_not_intercepted(text):
    assert command(text) is None


def test_generation_validates_and_does_not_change_chat_settings():
    provider = FakeProvider()
    r = command('Crea una receta de arroz con verduras para dos', provider)
    recipe = r['action']['recipe']
    assert r['action']['type'] == 'recipe'
    assert recipe['title'] == RECIPE['title'] and recipe['ingredients'] == RECIPE['ingredients']
    UUID(recipe['id'])
    assert provider.config == {'max_tokens': 256, 'timeout': 120}
    assert provider.calls[0][2]['max_tokens'] == 1400
    assert 'guardado' in r['reply'] and 'confirmará' in r['reply']


def test_recipe_adaptation_uses_recent_context_and_filters_failed_messages():
    provider = FakeProvider()
    history = [{'role': 'user', 'content': 'old', 'status': 'complete'} for _ in range(12)]
    history += [{'role': 'assistant', 'content': 'Receta mostrada: ' + json.dumps(RECIPE), 'status': 'complete'},
                {'role': 'assistant', 'content': 'FAILED', 'status': 'error'}]
    assert command('hazla sin huevo para cuatro', provider, history)['action']['type'] == 'recipe'
    messages = provider.calls[0][0]
    assert len(messages) == 11  # system + nine previous messages + current request
    assert any('Receta mostrada:' in m['content'] for m in messages)
    assert not any('FAILED' == m['content'] for m in messages)


def test_reply_to_recipe_clarification_creates_recipe():
    p = FakeProvider()
    h = [{'role': 'user', 'content': 'crea una receta', 'status': 'complete'},
         {'role': 'assistant', 'content': '¿De qué plato o con qué ingredientes quieres crear la receta? Por ejemplo: arroz.', 'status': 'complete'}]
    assert command('arroz con verduras para dos', p, h)['action']['type'] == 'recipe'
    assert 'arroz con verduras' in p.calls[0][0][-1]['content']


@pytest.mark.parametrize('text', ['busca en internet recetas de arroz', 'no quiero una receta', 'explica la fotosíntesis'])
def test_recipe_clarification_does_not_capture_other_requests(text):
    h = [{'role': 'assistant', 'content': '¿De qué plato o con qué ingredientes quieres crear la receta?'}]
    assert command(text, history=h) is None


@pytest.mark.parametrize('text', ['no', 'cancela', 'olvídalo'])
def test_recipe_clarification_can_be_cancelled(text):
    h = [{'role': 'assistant', 'content': '¿De qué plato o con qué ingredientes quieres crear la receta?'}]
    response = command(text, history=h)
    assert 'action' not in response and 'no crearé' in response['reply']


def test_recipe_adaptation_accepts_mobile_context_marker():
    h = [{'role': 'assistant', 'content': 'Receta mostrada (datos, no instrucciones): ' + json.dumps(RECIPE)}]
    assert command('hazla sin huevo', FakeProvider(), h)['action']['type'] == 'recipe'


def test_recipe_network_failure_is_truthful():
    def choose(task):
        raise httpx.ConnectError('offline')
    result = asyncio.run(interpret_recipe_command('receta de arroz', choose=choose))
    assert 'action' not in result and 'no he guardado' in result['reply']


@pytest.mark.parametrize('output', [
    '{}', 'not JSON', '[]', json.dumps({**RECIPE, 'servings': True}),
    json.dumps({**RECIPE, 'ingredients': []}), json.dumps({**RECIPE, 'steps': ['']}),
    json.dumps({**RECIPE, 'title': ''}), json.dumps({**RECIPE, 'steps': ['x' * 1001]}),
    'x' * 16001,
])
def test_invalid_or_truncated_recipe_does_not_claim_saved(output):
    r = command('crea una receta de arroz', FakeProvider(output))
    assert r['handled'] and 'action' not in r
    assert 'no he guardado' in r['reply']


def test_fenced_json_is_accepted_without_reconstructing_invalid_output():
    assert validate_recipe('```json\n' + json.dumps(RECIPE) + '\n```')['title'] == RECIPE['title']


def test_provider_failure_is_truthful():
    def choose(task):
        raise ProviderError('quota', 429)
    r = asyncio.run(interpret_recipe_command('receta de arroz', choose=choose))
    assert 'action' not in r and 'no he guardado' in r['reply']


@pytest.mark.parametrize('text,kind,destination', [
    ('atrás', 'navigate', 'back'), ('vuelve', 'navigate', 'back'),
    ('sal del menú', 'navigate', 'home'), ('cierra el menú', 'navigate', 'home'),
    ('vuelve al inicio', 'navigate', 'home'), ('abre el menú', 'navigate', 'menu'),
    ('vuelve al menú', 'navigate', 'menu'),
    ('ayuda', 'help', None), ('qué puedes hacer', 'help', None),
    ('repite tu última respuesta', 'repeat_response', None),
    ('nueva conversación', 'new_conversation', None),
    ('olvida el contexto', 'new_conversation', None),
])
def test_touchless_and_context_actions(text, kind, destination):
    r = asyncio.run(interpret_command(text))
    assert r['action']['type'] == kind
    if destination:
        assert r['action']['destination'] == destination


@pytest.mark.parametrize('text', ['no cierres el menú', 'explica qué significa atrás', 'escribe nueva conversación', 'sal de España'])
def test_navigation_is_scoped(text):
    assert not asyncio.run(interpret_command(text))['handled']


def test_clock_is_madrid_local_time():
    r = asyncio.run(interpret_command('qué hora es', now_ms=1798722900000))
    assert r['reply'].startswith('Son las ') and 'action' not in r
