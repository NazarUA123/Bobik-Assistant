from pathlib import Path
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app
from backend.shopping_list import interpret_shopping_command


@pytest.mark.parametrize('text', [
    'lista de la compra', 'abre la lista de la compra', 'muéstrame mi lista de compra',
    'lee la lista de compras', 'qué tengo en la lista de la compra', 'qué tengo que comprar',
    'BOBIK, puedes abrir la lista de la compra, por favor',
    'entra en la lista de la compra', 've a la lista de la compra',
])
def test_read_only_list_commands(text):
    result = interpret_shopping_command(text)
    assert result['handled'] and result['action'] == {'type': 'shopping_list'}


@pytest.mark.parametrize('text,kind,items', [
    ('añade leche y pan a la lista de la compra', 'shopping_add', ['leche', 'pan']),
    ('añade a la lista de la compra dos litros de leche y tomates', 'shopping_add', ['dos litros de leche', 'tomates']),
    ('Apunta CAFÉ, azúcar y arroz en mi lista de compras', 'shopping_add', ['CAFÉ', 'azúcar', 'arroz']),
    ('quita el pan de la lista de la compra', 'shopping_remove', ['el pan']),
    ('elimina de mi lista de compra pan y aceite', 'shopping_remove', ['pan', 'aceite']),
])
def test_item_changes_are_scoped_and_preserve_requested_names(text, kind, items):
    result = interpret_shopping_command(text)
    assert result['action'] == {'type': kind, 'items': items}
    assert 'He añadido' not in result['reply'] and 'He quitado' not in result['reply']


@pytest.mark.parametrize('text,completed,items', [
    ('marca leche como comprada', True, ['leche']),
    ('marca leche y pan como comprados en la lista de la compra', True, ['leche', 'pan']),
    ('marca leche como pendiente', False, ['leche']),
    ('desmarca el pan de la lista de la compra', False, ['el pan']),
])
def test_marking_products(text, completed, items):
    result = interpret_shopping_command(text)
    assert result['action'] == {'type': 'shopping_check', 'items': items, 'completed': completed}


@pytest.mark.parametrize('text', ['vacía la lista de la compra', 'borra mi lista de compras entera', 'limpia la lista de compra'])
def test_explicit_clear(text):
    assert interpret_shopping_command(text)['action'] == {'type': 'shopping_clear'}


@pytest.mark.parametrize('text,page', [('lee la página dos de la lista de la compra', 2), ('lista de la compra página 3', 3), ('página cinco de mi lista de compras', 5)])
def test_voice_pagination(text, page):
    assert interpret_shopping_command(text)['action'] == {'type': 'shopping_list', 'page': page}


@pytest.mark.parametrize('text', [
    'no añadas leche a la lista de la compra', 'no borres la lista de la compra',
    'explica cómo añadir pan a la lista de la compra', 'escribe borra la lista de la compra',
    'añade sal a la receta', 'quita el tiempo', 'añade leche', 'compra una televisión',
    'qué significa lista de la compra', 'busca en internet listas de compra', '', None,
])
def test_unrelated_or_negated_commands_are_not_executed(text):
    assert interpret_shopping_command(text) is None


def test_limits_do_not_return_partial_actions():
    result = interpret_shopping_command('añade ' + ' y '.join('producto'+str(i) for i in range(21)) + ' a la lista de la compra')
    assert result['handled'] and 'action' not in result
    assert 'action' not in interpret_shopping_command('añade '+ 'x'*121 + ' a la lista de la compra')


def test_endpoint_interprets_without_mutating_or_fabricating_device_success(tmp_path):
    def blocked(request):
        raise AssertionError('Shopping list must not need a provider or network')
    app = create_app(tmp_path, transport=httpx.MockTransport(blocked))
    with TestClient(app) as c:
        c.get('/api/session')
        for text,kind in [('añade leche a la lista de la compra', 'shopping_add'), ('lista de la compra', 'shopping_list'), ('marca leche como comprada', 'shopping_check')]:
            response = c.post('/api/assistant/command', json={'text': text})
            assert response.status_code == 200
            assert response.json()['action']['type'] == kind
        assert not app.state.db.conversations()
        confirmed = c.post('/api/assistant/context', json={'text': 'añade leche a la lista de la compra', 'reply': 'No he podido guardar los productos en el móvil.'})
        assert confirmed.status_code == 200
        history = app.state.db.history(confirmed.json()['conversation_id'])
        assert history[-1]['content'] == 'No he podido guardar los productos en el móvil.'
