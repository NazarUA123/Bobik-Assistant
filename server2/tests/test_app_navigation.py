"""App navigation is explicit, bounded, and confirmed by the phone."""
import asyncio
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.assistant_actions import interpret_command


@pytest.mark.parametrize('text,destination', [
    ('abre los ajustes', 'settings'),
    ('entra en ajustes', 'settings'),
    ('ve a la configuración de BOBIK', 'settings'),
    ('Bobik, por favor, abre ajustes de voz', 'voice_settings'),
    ('abre el micrófono', 'voice_settings'),
    ('abre ajustes de conexión', 'connection_settings'),
    ('entra en ajustes de pantalla', 'display_settings'),
    ('vuelve a los ajustes de sistema', 'system_settings'),
    ('abre ajustes de los botones físicos', 'button_settings'),
    ('abre modo Live', 'live_settings'),
    ('entra en la conversación', 'chat'),
    ('entra en mis recetas', 'recipes'),
    ('ve a la agenda', 'agenda'),
    ('entra en mis avisos', 'agenda'),
    ('activa manos libres', 'hands_free_on'),
    ('habilita el modo manos libres', 'hands_free_on'),
    ('desactiva manos libres', 'hands_free_off'),
    ('quita el modo manos libres', 'hands_free_off'),
    ('activa la pantalla siempre encendida', 'screen_awake_on'),
    ('desactiva pantalla siempre encendida', 'screen_awake_off'),
    ('sal de los ajustes', 'home'),
    ('cierra ajustes de voz', 'home'),
    ('cierra la lista de la compra', 'home'),
    ('sal de la lista de compra', 'home'),
    ('cierra la ventana', 'home'),
    ('cierra esta ventana', 'home'),
    ('cierra la ventana del buscador', 'home'),
    ('cierra la ventana de la búsqueda', 'home'),
    ('cierra la búsqueda en internet', 'home'),
    ('cierra el buscador y vuelve al inicio', 'home'),
    ('sal de los ajustes y regresa al inicio', 'home'),
])
def test_explicit_navigation(text, destination):
    result = asyncio.run(interpret_command(text))
    assert result['handled']
    assert result['action'] == {'type': 'navigate', 'destination': destination}


@pytest.mark.parametrize('text', [
    'no abras los ajustes', 'no actives manos libres',
    'explícame cómo abrir los ajustes', 'escribe abre los ajustes',
    'si digo cierra ventana qué pasa', 'quiero saber qué significa configuración',
    'busca en internet ajustes de voz', 'abre los ajustes de privacidad de Android',
    'cierra la ventana y borra mis recetas', 'abre ajustes y vuelve al inicio',
    'apaga la pantalla', 'sal de España', 'cierra una ventana de mi casa',
])
def test_navigation_does_not_intercept_unrelated_or_chained_requests(text):
    assert not asyncio.run(interpret_command(text))['handled']


@pytest.mark.parametrize('text', ['cierra el panel', 'cierra el tiempo', 'vuelve a la cara'])
def test_existing_panel_close_contract_is_preserved(text):
    assert asyncio.run(interpret_command(text))['action']['type'] == 'close_panel'


def test_existing_agenda_open_contract_is_preserved():
    assert asyncio.run(interpret_command('abre mi agenda'))['action']['type'] == 'agenda'
