"""Voice actions use local parsing, real weather data, and honest clarification."""
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
import sys
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.assistant_actions import interpret_command
from backend.main import create_app

TZ = ZoneInfo('Europe/Madrid')
NOW = datetime(2026, 12, 31, 14, 15, tzinfo=TZ)
NOW_MS = int(NOW.timestamp() * 1000)
ROUTE = '/api/assistant/command'


def command(text, **kwargs):
    return asyncio.run(interpret_command(text, now_ms=NOW_MS, **kwargs))


@pytest.mark.parametrize('text,milliseconds', [
    ('pon un temporizador de cinco minutos', 300000),
    ('temporizador de una hora y media', 5400000),
    ('Bobik, por favor, ponme un temporizador de treinta y cinco minutos', 2100000),
    ('puedes poner un temporizador de 2 minutos y 30 segundos', 150000),
    ('temporizador de media hora', 1800000),
    ('temporizador de un cuarto de hora', 900000),
])
def test_timer_numbers_and_composite_durations(text, milliseconds):
    result = command(text)
    assert result['handled']
    action = result['action']
    assert action['type'] == 'schedule' and action['kind'] == 'timer'
    assert action['duration_ms'] == milliseconds
    assert action['due_at_ms'] == NOW_MS + milliseconds
    UUID(action['id'])


@pytest.mark.parametrize('text,hour,day', [
    ('pon una alarma a las 18:30', 18, 31),
    ('despiértame mañana a las 08:30', 8, 1),
    ('alarma para mañana a las ocho y media de la mañana', 8, 1),
    ('alarma a las seis y media de la tarde', 18, 31),
])
def test_alarm_date_uses_madrid(text, hour, day):
    action = command(text)['action']
    when = datetime.fromtimestamp(action['due_at_ms'] / 1000, TZ)
    assert action['kind'] == 'alarm'
    assert (when.hour, when.minute, when.day) == (hour, 30, day)


@pytest.mark.parametrize('text,title', [
    ('recuérdame llamar a Mamá mañana a las 18:00', 'llamar a Mamá'),
    ('crea un recordatorio para beber Agua en veinte minutos', 'beber Agua'),
    ('recuérdame en cinco minutos que llame a Ana', 'llame a Ana'),
    ('recuérdame en diez minutos beber Agua', 'beber Agua'),
    ('recuérdame dentro de una hora y media llamar a Ana', 'llamar a Ana'),
])
def test_reminder_title_is_preserved(text, title):
    action = command(text)['action']
    assert action['kind'] == 'reminder'
    assert action['title'] == title
    assert action['due_at_ms'] > NOW_MS


def test_reminder_time_before_title_keeps_compound_duration():
    action = command('recuérdame en dos minutos y treinta segundos beber agua')['action']
    assert action['title'] == 'beber agua'
    assert action['duration_ms'] == 150000


@pytest.mark.parametrize('text', [
    'pon una alarma a las ocho', 'pon una alarma hoy a las 08:00',
    'pon un temporizador', 'temporizador de menos cinco minutos',
    'recuérdame en cinco minutos', 'recuérdame comprar pan',
    'sube el volumen al máximo',
])
def test_ambiguous_or_unsupported_command_asks_without_action(text):
    result = command(text)
    assert result['handled'] and result['reply']
    assert 'action' not in result


@pytest.mark.parametrize('text', [
    'No subas el volumen', 'explica cómo funciona una alarma',
    'dime cómo poner un temporizador', 'imagina una alarma a las 18:00',
    'si sube el volumen me molesta', 'me gustan los recordatorios',
    '¿Qué significa tiempo?', 'Hola Bobik', 'escribe sube el volumen',
])
def test_conversation_and_negation_do_not_execute(text):
    assert command(text) == {'handled': False, 'reply': ''}


@pytest.mark.parametrize('text,direction', [
    ('sube el volumen', 'up'), ('puedes bajar el volumen del móvil', 'down'),
    ('aumenta un poco el volumen', 'up'), ('reduce el volumen un poco', 'down'),
])
def test_volume_is_mobile_media_step(text, direction):
    assert command(text)['action'] == {'type': 'volume', 'direction': direction, 'steps': 1}


@pytest.mark.parametrize('text,mode', [
    ('activa modo live', 'follow_up'),
    ('modo Live', 'follow_up'),
    ('modo Live automático', 'auto'), ('activa el modo Live de seguimiento', 'follow_up'),
    ('activa modo auto', 'auto'), ('modo automático', 'auto'),
    ('desactiva el modo auto', 'off'),
    ('desactiva Live', 'off'), ('modo Live apagado', 'off'),
])
def test_live_mode(text, mode):
    assert command(text)['action'] == {'type': 'live', 'mode': mode}


@pytest.mark.parametrize('text,kind', [
    ('abre mi agenda', 'agenda'), ('muéstrame mis alarmas', 'agenda'),
    ('qué temporizadores tengo', 'agenda'), ('cierra el tiempo', 'close_panel'),
    ('vuelve a la cara', 'close_panel'),
])
def test_mobile_panels(text, kind):
    assert command(text)['action'] == {'type': kind}


def weather_transport(calls, *, status=200, update=None):
    def handle(request):
        calls.append(request)
        assert request.url.host == 'api.open-meteo.com'
        assert request.url.params['latitude'] == '40.322'
        assert request.url.params['longitude'] == '-3.865'
        assert request.url.params['timezone'] == 'Europe/Madrid'
        start = NOW.replace(hour=0, minute=0)
        times = [(start + timedelta(hours=n)).isoformat() for n in range(48)]
        payload = {
            'current': {'time': NOW.isoformat(), 'temperature_2m': 12.5, 'weather_code': 2},
            'hourly': {'time': times, 'temperature_2m': [10 + n % 10 for n in range(48)],
                       'weather_code': [0] * 48},
        }
        if update is not None:
            update(payload)
        return httpx.Response(status, json=payload)
    return httpx.MockTransport(handle)


def test_weather_fixed_location_current_hourly_and_cache():
    calls = []
    transport = weather_transport(calls)
    first = command('muéstrame el tiempo', transport=transport)
    assert first['action']['location'] == 'Móstoles'
    assert first['action']['current']['temperature'] == 12.5
    assert len(first['action']['hourly']) == 34
    assert '12.5' in first['reply']
    first['action']['current']['temperature'] = 99
    second = command('el tiempo mañana en Móstoles', transport=transport)
    assert second['action']['current']['temperature'] == 12.5
    assert 'Mañana en Móstoles' in second['reply']
    assert len(calls) == 1


def test_weather_real_details_daily_values_and_cache_isolation():
    def details(payload):
        payload['current'].update(relative_humidity_2m=56, wind_speed_10m=12.4, is_day=0)
        payload['hourly'].update(relative_humidity_2m=[63]*48, wind_speed_10m=[8.2]*48, is_day=[1]*48)
        payload['daily'] = {'time': ['2026-12-31', '2027-01-01'],
                            'temperature_2m_max': [14.5, 15], 'temperature_2m_min': [2.5, 3]}

    calls = []
    transport = weather_transport(calls, update=details)
    first = command('el tiempo', transport=transport)['action']
    assert first['current']['humidity'] == 56 and first['current']['wind_speed'] == 12.4
    assert first['current']['is_day'] is False
    assert first['hourly'][0]['humidity'] == 63 and first['hourly'][0]['wind_speed'] == 8.2
    assert first['hourly'][0]['is_day'] is True
    assert first['daily'] == [
        {'date': '2026-12-31', 'temperature_max': 14.5, 'temperature_min': 2.5},
        {'date': '2027-01-01', 'temperature_max': 15, 'temperature_min': 3},
    ]
    assert 'is_day' in calls[0].url.params['current'].split(',')
    assert {'relative_humidity_2m', 'wind_speed_10m', 'is_day'} <= set(calls[0].url.params['hourly'].split(','))
    assert calls[0].url.params['daily'] == 'temperature_2m_max,temperature_2m_min'
    first['daily'][0]['temperature_max'] = 99
    second = command('el tiempo', transport=transport)['action']
    assert second['daily'][0]['temperature_max'] == 14.5
    assert len(calls) == 1


def test_weather_missing_details_stay_absent():
    result = command('el tiempo', transport=weather_transport([]))['action']
    assert result['daily'] == []
    assert not {'humidity', 'wind_speed', 'is_day'} & result['current'].keys()
    assert all(not {'humidity', 'wind_speed', 'is_day'} & hour.keys() for hour in result['hourly'])


@pytest.mark.parametrize('source,value,target', [
    ('relative_humidity_2m', -1, 'humidity'), ('relative_humidity_2m', 101, 'humidity'),
    ('relative_humidity_2m', True, 'humidity'), ('relative_humidity_2m', '56', 'humidity'),
    ('wind_speed_10m', -1, 'wind_speed'), ('wind_speed_10m', 501, 'wind_speed'),
    ('is_day', 2, 'is_day'), ('is_day', '1', 'is_day'),
])
def test_weather_invalid_optional_values_are_omitted(source, value, target):
    def details(payload):
        payload['current'][source] = value
        payload['hourly'][source] = [value]*48
    result = command('el tiempo', transport=weather_transport([], update=details))['action']
    assert target not in result['current']
    assert all(target not in hour for hour in result['hourly'])


@pytest.mark.parametrize('bad_column', [None, {}, '56', [56], [56]*193])
def test_weather_malformed_optional_hourly_columns_do_not_break_forecast(bad_column):
    def details(payload):
        payload['hourly'].update(relative_humidity_2m=bad_column, wind_speed_10m=bad_column, is_day=bad_column)
    result = command('el tiempo', transport=weather_transport([], update=details))['action']
    assert len(result['hourly']) == 34
    assert all(not {'humidity', 'wind_speed', 'is_day'} & hour.keys() for hour in result['hourly'])


@pytest.mark.parametrize('daily', [
    None, [], {'time': ['2026-12-31'], 'temperature_2m_max': [10], 'temperature_2m_min': []},
    {'time': ['2026-12-31']*17, 'temperature_2m_max': [10]*17, 'temperature_2m_min': [0]*17},
    {'time': ['2026-02-30'], 'temperature_2m_max': [10], 'temperature_2m_min': [0]},
    {'time': ['2026-12-31T00:00'], 'temperature_2m_max': [10], 'temperature_2m_min': [0]},
    {'time': ['2026-12-31'], 'temperature_2m_max': [0], 'temperature_2m_min': [10]},
    {'time': ['2026-12-31'], 'temperature_2m_max': [101], 'temperature_2m_min': [0]},
    {'time': ['2026-12-31'], 'temperature_2m_max': ['10'], 'temperature_2m_min': [0]},
])
def test_weather_malformed_daily_details_do_not_invent_maximum_minimum(daily):
    result = command('el tiempo', transport=weather_transport([], update=lambda p: p.update(daily=daily)))['action']
    assert result['daily'] == []
    assert result['current']['temperature'] == 12.5


@pytest.mark.parametrize('text', [
    '¿Qué tempo hace ahora mismo en mostoles?',
    'Bobik, dime qué tiempo hace ahora mismo en Móstoles',
    'busca el tiempo', 'búscame el tiempo en Móstoles',
    'puedes buscar el tiempo ahora',
    'muéstrame el tiempo ahora mismo',
    'cómo está el tiempo en este momento',
    'qué tiempo hace actualmente en Móstoles',
    'qué tiempo hace ahora mismo, en Móstoles',
])
def test_spoken_weather_variants_use_real_weather(text):
    result = command(text, transport=weather_transport([]))
    assert result['action']['type'] == 'weather'
    assert result['action']['location'] == 'Móstoles'
    assert result['action']['current']['temperature'] == 12.5


@pytest.mark.parametrize('text', [
    'busca una explicación del tempo musical',
    'dime qué tempo tiene una marcha',
    'no busques el tiempo',
    'busca cómo consultar el tiempo',
])
def test_weather_normalization_does_not_capture_other_searches(text):
    assert command(text) == {'handled': False, 'reply': ''}


@pytest.mark.parametrize('text', ['el tiempo en Madrid', 'qué tiempo hace la semana que viene'])
def test_weather_does_not_invent_unsupported_forecasts(text):
    calls = []
    result = command(text, transport=weather_transport(calls))
    assert result['handled'] and result['action']['type'] == 'weather'
    assert result['action']['unavailable'] and 'current' not in result['action']
    assert not calls


def test_weather_failure_is_honest():
    result = command('qué tiempo hace', transport=weather_transport([], status=503))
    assert result['handled'] and result['action']['type'] == 'weather'
    assert result['action']['unavailable'] and result['action']['message'] == result['reply']
    assert 'current' not in result['action']
    assert 'No he podido conectar' in result['reply']


@pytest.mark.parametrize('text', [
    'qué temperatura hace', 'a cuántos grados estamos', 'va a llover mañana',
    'mañana lloverá', 'hoy hace frío', 'esta tarde hará calor', 'hay viento',
    'necesito paraguas mañana', 'dime si mañana va a llover',
    'quiero saber la temperatura', 'cuál es la humedad', 'previsión meteorológica',
    'dime el pronóstico del tiempo', 'qué probabilidad hay de lluvia',
])
def test_natural_weather_questions_always_open_weather(text):
    result = command(text, transport=weather_transport([]))
    assert result['action']['type'] == 'weather'
    assert result['action']['current']['temperature'] == 12.5


@pytest.mark.parametrize('text', [
    'cuánto tiempo tarda el tren', 'qué tiempo verbal es cantaba',
    'temperatura del horno', 'qué temperatura corporal es normal',
    'cuánto tiempo queda para Navidad', 'explícame por qué llueve',
])
def test_non_meteorological_questions_do_not_request_weather(text):
    calls = []
    result = command(text, transport=weather_transport(calls))
    assert not calls
    assert result.get('action', {}).get('type') != 'weather'


@pytest.mark.parametrize('day', [(2027, 3, 28), (2027, 10, 31)])
def test_alarm_rejects_missing_or_duplicate_dst_time(day):
    now = datetime(*day, 0, tzinfo=TZ)
    result = asyncio.run(interpret_command('alarma hoy a las 02:30', now_ms=int(now.timestamp()*1000)))
    assert result['handled'] and 'action' not in result
    assert 'cambio de hora' in result['reply']


def test_command_api_session_schema_and_no_provider_or_scheduling(tmp_path, monkeypatch):
    app = create_app(tmp_path, transport=httpx.MockTransport(lambda _: (_ for _ in ()).throw(AssertionError('network'))))
    monkeypatch.setattr(app.state.conversations, 'prepare', lambda _: (_ for _ in ()).throw(AssertionError('chat')))
    with TestClient(app) as client:
        assert client.post(ROUTE, json={'text': 'sube el volumen'}).status_code == 401
        client.get('/api/session')
        assert client.post(ROUTE, json={'text': 'sube el volumen'}, headers={'origin': 'https://evil.test'}).status_code == 403
        assert client.post(ROUTE, content='{}', headers={'content-type': 'text/plain'}).status_code == 415
        for payload in ({}, {'text': ''}, {'text': ' '}, {'text': 3}, {'text': 'x'*1501}, {'text': 'hola', 'execute': True}):
            assert client.post(ROUTE, json=payload).status_code == 422
        assert client.post(ROUTE+'?execute=yes', json={'text': 'hola'}).status_code == 422
        result = client.post(ROUTE, json={'text': 'pon un temporizador de dos minutos'})
        assert result.status_code == 200
        assert result.json()['action']['duration_ms'] == 120000
        assert client.post(ROUTE, json={'text': 'hola'}).json() == {'handled': False, 'reply': ''}
        assert app.state.db.conversations() == []
        with app.state.db.connect() as conn:
            assert conn.execute('SELECT count(*) FROM actions').fetchone()[0] == 0
