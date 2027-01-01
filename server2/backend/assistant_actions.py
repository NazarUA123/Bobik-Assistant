"""Deterministic Spanish voice intents; Android owns action execution.

``interpret_command`` returns ``handled`` and ``reply`` for every input. A
successful intent also contains one ``action``. No schedules or device settings
are changed here. Weather is the only network operation, against Open-Meteo's
fixed Móstoles coordinates. Inject an httpx transport to test without a network.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as datetime_timezone
import math
import re
import time
import unicodedata
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from .tls import verified_context


_WEATHER_URL = 'https://api.open-meteo.com/v1/forecast'
_WEATHER_CACHE_SECONDS = 120
_MAX_DURATION_MS = 365 * 24 * 60 * 60 * 1000
# A small bounded cache. The transport is part of the key, so tests and separate
# injected clients cannot accidentally share data with the real network.
_weather_cache: dict[tuple[object, str], tuple[float, dict]] = {}
_NUMBERS = {
    'cero': 0, 'un': 1, 'uno': 1, 'una': 1, 'dos': 2, 'tres': 3,
    'cuatro': 4, 'cinco': 5, 'seis': 6, 'siete': 7, 'ocho': 8, 'nueve': 9,
    'diez': 10, 'once': 11, 'doce': 12, 'trece': 13, 'catorce': 14,
    'quince': 15, 'dieciseis': 16, 'diecisiete': 17, 'dieciocho': 18,
    'diecinueve': 19, 'veinte': 20, 'veintiun': 21, 'veintiuno': 21,
    'veintiuna': 21, 'veintidos': 22, 'veintitres': 23, 'veinticuatro': 24,
    'veinticinco': 25, 'veintiseis': 26, 'veintisiete': 27,
    'veintiocho': 28, 'veintinueve': 29, 'treinta': 30, 'cuarenta': 40,
    'cincuenta': 50, 'sesenta': 60, 'setenta': 70, 'ochenta': 80,
    'noventa': 90, 'cien': 100, 'ciento': 100, 'doscientos': 200,
    'doscientas': 200, 'trescientos': 300, 'trescientas': 300,
    'cuatrocientos': 400, 'cuatrocientas': 400, 'quinientos': 500,
    'quinientas': 500, 'seiscientos': 600, 'seiscientas': 600,
    'setecientos': 700, 'setecientas': 700, 'ochocientos': 800,
    'ochocientas': 800, 'novecientos': 900, 'novecientas': 900,
}
_UNITS = {'segundo': 1000, 'minuto': 60000, 'hora': 3600000, 'dia': 86400000}
_VERB = r'(?:pon(?:me)?|crea(?:me)?|programa(?:me)?|inicia(?:me)?|activa(?:me)?|establece(?:me)?|(?:poner|crear|programar|iniciar|activar|establecer)(?:me)?)'
_SCHEDULE = re.compile(
    rf'^(?:{_VERB}\s+(?:(?:un|una|el|la)\s+)?)?'
    r'(?P<kind>temporizador|timer|cuenta atras|alarma|recordatorio)\b(?P<rest>.*)$')
_DAYPART = r'(?:manana|tarde|noche|madrugada)'
_CLOCK = re.compile(
    r'^(?:(?P<day1>hoy|manana)\s+)?a\s+(?:la|las)\s+'
    r'(?P<clock>.+?)(?:\s+(?:de|por)\s+la\s+(?P<part>' + _DAYPART + r'))?'
    r'(?:\s+(?:de\s+)?(?P<day2>hoy|manana))?$')
_WEATHER_CODES = {
    0: 'despejado', 1: 'principalmente despejado', 2: 'parcialmente nublado',
    3: 'cubierto', 45: 'niebla', 48: 'niebla con escarcha',
    51: 'llovizna ligera', 53: 'llovizna', 55: 'llovizna intensa',
    56: 'llovizna helada ligera', 57: 'llovizna helada',
    61: 'lluvia ligera', 63: 'lluvia', 65: 'lluvia intensa',
    66: 'lluvia helada ligera', 67: 'lluvia helada',
    71: 'nieve ligera', 73: 'nieve', 75: 'nieve intensa', 77: 'granizo menudo',
    80: 'chubascos ligeros', 81: 'chubascos', 82: 'chubascos intensos',
    85: 'chubascos de nieve', 86: 'chubascos de nieve intensos',
    95: 'tormenta', 96: 'tormenta con granizo', 99: 'tormenta con granizo intenso',
}


def _fold(value: str) -> str:
    return ''.join(char for char in unicodedata.normalize('NFD', value.lower())
                   if unicodedata.category(char) != 'Mn')


def _answer(reply: str, action: dict | None = None) -> dict:
    result = {'handled': True, 'reply': reply}
    if action is not None:
        result['action'] = action
    return result


def _number(value: str) -> float | None:
    value = value.strip()
    if re.fullmatch(r'\d+(?:[.,]\d+)?', value):
        number = float(value.replace(',', '.'))
        return number if number <= 1000000 else None
    if value in ('medio', 'media'):
        return .5
    if value in ('un cuarto', 'un cuarto de'):
        return .25
    if value in _NUMBERS:
        return _NUMBERS[value]
    tokens = value.split()
    if len(tokens) == 3 and tokens[1] == 'y':
        tens, ones = _NUMBERS.get(tokens[0]), _NUMBERS.get(tokens[2])
        if tens in range(30, 100, 10) and ones in range(1, 10):
            return tens + ones
    if tokens and _NUMBERS.get(tokens[0], 0) in range(100, 1000, 100):
        rest = _number(' '.join(tokens[1:]))
        if rest is not None and 0 < rest < 100 and tokens[0] != 'cien':
            return _NUMBERS[tokens[0]] + rest
    return None


def _duration(value: str) -> int | None:
    value = re.sub(r'^(?:dentro de|en|de|para)\s+', '', value.strip())
    parts = re.split(r'\b(segundos?|minutos?|horas?|dias?)\b', value)
    if len(parts) < 3:
        return None
    total = 0.0
    seen = set()
    last_unit = 0
    for index in range(0, len(parts) - 1, 2):
        number_text = parts[index].strip(' ,')
        if index and number_text.startswith('y '):
            number_text = number_text[2:]
        number = _number(number_text)
        unit = parts[index + 1].rstrip('s')
        if number is None or unit in seen:
            return None
        seen.add(unit)
        last_unit = _UNITS[unit]
        total += number * last_unit
    tail = parts[-1].strip(' ,')
    if tail:
        if tail in ('y media', 'y medio'):
            total += .5 * last_unit
        elif tail == 'y cuarto':
            total += .25 * last_unit
        else:
            return None
    milliseconds = round(total)
    return milliseconds if 1000 <= milliseconds <= _MAX_DURATION_MS else None


@dataclass(frozen=True)
class _When:
    due_at_ms: int | None = None
    duration_ms: int | None = None
    error: str | None = None


def _temporal(value: str, now: datetime) -> _When:
    value = re.sub(r'^para\s+', '', value.strip())
    if value.startswith(('en ', 'dentro de ')):
        duration = _duration(value)
        if duration is None:
            return _When(error='Indica una duración válida entre un segundo y 365 días, por ejemplo «en veinte minutos».')
        return _When(int(now.timestamp() * 1000) + duration, duration)
    match = _CLOCK.fullmatch(value)
    if not match:
        return _When(error='Indica cuándo: por ejemplo «en veinte minutos» o «mañana a las 18:30».')
    day1, day2 = match['day1'], match['day2']
    if day1 and day2 and day1 != day2:
        return _When(error='¿La fecha es hoy o mañana?')
    day = day1 or day2
    clock = match['clock']
    numeric = re.fullmatch(r'(\d{1,2}):(\d{1,2})', clock)
    if numeric:
        hour, minute = map(int, numeric.groups())
    else:
        minute = 0
        hour_text = clock
        for suffix, amount in ((' y media', 30), (' y cuarto', 15), (' menos cuarto', -15)):
            if clock.endswith(suffix):
                hour_text, minute = clock[:-len(suffix)], amount
                break
        else:
            split = clock.split(' y ')
            if len(split) == 2:
                hour_text, minutes_text = split
                parsed_minute = _number(minutes_text)
                if parsed_minute is None or parsed_minute != int(parsed_minute):
                    return _When(error='La hora no es válida. Usa, por ejemplo, «18:30».')
                minute = int(parsed_minute)
        parsed_hour = _number(hour_text)
        if parsed_hour is None or parsed_hour != int(parsed_hour):
            return _When(error='La hora no es válida. Usa, por ejemplo, «18:30».')
        hour = int(parsed_hour)
    if not 0 <= hour <= 23 or not -15 <= minute <= 59:
        return _When(error='La hora no es válida. Usa horas de 00:00 a 23:59.')
    part = match['part']
    if part:
        if not 1 <= hour <= 12:
            return _When(error='Combina una hora de 1 a 12 con mañana, tarde o noche; o usa el formato de 24 horas.')
        if part in ('manana', 'madrugada'):
            hour %= 12
        elif part == 'tarde':
            hour = hour % 12 + 12
        else:
            # «Una de la noche» is 01:00; «ocho de la noche» is 20:00.
            hour = hour % 12 + (12 if 6 <= hour <= 11 else 0)
    elif not numeric and 1 <= hour <= 12:
        return _When(error='¿A qué hora exactamente, de la mañana o de la tarde? También puedes decirla en formato de 24 horas, como «08:00».')
    date = now.date() + timedelta(days=1 if day == 'manana' else 0)
    wall = datetime.combine(date, datetime.min.time()) + timedelta(hours=hour, minutes=minute)
    candidate = wall.replace(tzinfo=now.tzinfo)
    if day is None and candidate <= now:
        wall += timedelta(days=1)
        candidate = wall.replace(tzinfo=now.tzinfo)
    if candidate <= now:
        return _When(error='Esa hora ya ha pasado. Indica una hora futura o di «mañana».')
    # Reject both the missing spring hour and the duplicated autumn hour.
    restored = candidate.astimezone(datetime_timezone.utc).astimezone(now.tzinfo).replace(tzinfo=None)
    if restored != wall:
        return _When(error='Esa hora no existe por el cambio de hora. Elige otra hora.')
    if wall.replace(tzinfo=now.tzinfo, fold=0).utcoffset() != wall.replace(tzinfo=now.tzinfo, fold=1).utcoffset():
        return _When(error='Esa hora ocurre dos veces por el cambio de hora. Indica una duración, por ejemplo «en dos horas».')
    return _When(int(candidate.timestamp() * 1000))


def _reminder(rest: str, original: str, now: datetime) -> tuple[_When, str]:
    candidates: list[tuple[_When, str]] = []
    # Spoken relative times also work without «que»: «en diez minutos beber agua».
    # Prefer the longest valid duration so compound times stay together.
    if rest.startswith(('en ', 'dentro de ')):
        for split in reversed(list(re.finditer(r'\s+', rest))):
            when = _temporal(rest[:split.start()], now)
            if when.due_at_ms is not None:
                title = original[split.end():].strip(' ,')
                if title:
                    return when, re.sub(r'^(?:que|para)\s+', '', title, flags=re.IGNORECASE).strip()
    # A title followed by its time: «beber agua en veinte minutos».
    for match in re.finditer(r'\b(?:dentro de|en|hoy|manana|a las?|para (?:hoy|manana|a las?))\b', rest):
        before = original[:match.start()].strip(' ,')
        if before:
            candidates.append((_temporal(rest[match.start():], now), before))
    # A time followed by a title: «en cinco minutos que llame a mamá».
    for match in re.finditer(r'\s+(?:para|que)\s+|,\s*', rest):
        before = rest[:match.start()].strip()
        title = original[match.end():].strip(' ,')
        if before and title:
            candidates.append((_temporal(before, now), title))
    for when, title in candidates:
        if when.due_at_ms is not None:
            return when, re.sub(r'^(?:que|para)\s+', '', title, flags=re.IGNORECASE).strip()
    if candidates:
        return candidates[0]
    when = _temporal(rest, now)
    if when.due_at_ms is not None:
        return _When(error='¿Qué quieres que te recuerde?'), ''
    return _When(error='Di qué quieres recordar y cuándo, por ejemplo «recuérdame llamar a mamá mañana a las 18:00».'), ''


def _schedule(text: str, original: str, now: datetime) -> dict | None:
    match = _SCHEDULE.match(text)
    title = ''
    if match:
        kind = {'temporizador': 'timer', 'timer': 'timer', 'cuenta atras': 'timer',
                'alarma': 'alarm', 'recordatorio': 'reminder'}[match['kind']]
        rest = match['rest'].strip()
        rest_original = original[match.start('rest'):].strip()
    else:
        match = re.match(r'^(recuerdame|recordarme|despiertame|despertarme)\b\s*(.*)$', text)
        if not match:
            return None
        kind = 'reminder' if match[1] in ('recuerdame', 'recordarme') else 'alarm'
        rest = match[2]
        rest_original = original[match.start(2):]
    if kind == 'timer':
        duration = _duration(rest)
        if duration is None:
            return _answer('¿De cuánto tiempo? Indica una duración entre un segundo y 365 días, como «cinco minutos» o «una hora y media».')
        when = _When(int(now.timestamp() * 1000) + duration, duration)
        title = 'Temporizador'
    elif kind == 'alarm':
        when = _temporal(rest, now)
        title = 'Alarma'
    else:
        # The optional «para» introduces the entire reminder, not its title.
        prefix = re.match(r'^(?:para\s+)', rest)
        if prefix:
            rest, rest_original = rest[prefix.end():], rest_original[prefix.end():]
        when, title = _reminder(rest, rest_original, now)
        title = re.sub(r'^(?:que|para)\s+', '', title, flags=re.IGNORECASE).strip()
        if not title and not when.error:
            return _answer('¿Qué quieres que te recuerde?')
        if len(title) > 240:
            return _answer('Resume el texto del recordatorio en 240 caracteres como máximo.')
    if when.error:
        return _answer(when.error)
    action = {'type': 'schedule', 'id': str(uuid4()), 'kind': kind,
              'due_at_ms': when.due_at_ms, 'title': title}
    if when.duration_ms is not None:
        action['duration_ms'] = when.duration_ms
    at = datetime.fromtimestamp(when.due_at_ms / 1000, now.tzinfo)
    label = {'timer': 'el temporizador', 'alarm': 'la alarma', 'reminder': 'el recordatorio'}[kind]
    reply = f'El móvil programará {label} para el {at:%d/%m} a las {at:%H:%M}.'
    if kind == 'reminder':
        reply += f' {title}.'
    return _answer(reply, action)


def _finite(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _weather_unavailable(reply: str) -> dict:
    """Keep the weather screen reachable even when there are no usable samples."""
    return _answer(reply, {'type': 'weather', 'unavailable': True,
                           'message': reply, 'location': 'Móstoles'})


def _weather_question(value: str) -> bool:
    # Match weather subjects and natural questions, never the word «tiempo» on
    # its own inside duration questions such as «cuánto tiempo tarda el tren».
    if re.search(r'\btiempo (?:verbal|tarda|queda|falta|lleva|dura|necesito|de (?:coccion|espera|viaje))\b', value):
        return False
    if re.search(r'\b(?:temperatura|humedad) (?:corporal|del (?:horno|motor|agua|movil)|de (?:coccion|la (?:comida|habitacion)))\b', value):
        return False
    value = re.sub(r'^(?:hoy|manana|esta (?:tarde|noche)|ahora)[, ]+', '', value)
    subject = r'(?:tiempo|clima|temperatura|pronostico(?: del tiempo)?|prevision(?: meteorologica| del tiempo)?|humedad|sensacion termica)'
    return bool(re.match(
        rf'^(?:(?:(?:dime|consulta|consultame|abre|abrir|ver) )?(?:el |la )?{subject}(?:$|\b (?:en|de|para|hoy|manana|ahora|por horas|hora por hora)\b)|'
        rf'(?:que|cual es|cual sera|como (?:esta|estara|va|viene)) (?:el |la )?{subject}\b|'
        r'(?:que|cual) temperatura (?:hace|hay|tenemos|tendremos|hara)\b|'
        r'(?:a cuantos|cuantos) grados (?:hace|hay|estamos|estaremos|hara)\b|'
        r'(?:que|cual es la) (?:probabilidad|posibilidad) (?:hay )?de (?:lluvia|que llueva|nieve)\b|'
        r'(?:(?:va a|puede|podria|suele) )?(?:llover|llueve|llovera|lloviendo|nevar|nieva|nevara)\b|'
        r'(?:esta|estara) (?:lloviendo|nevando|nublado|despejado)\b|'
        r'(?:hace|hara|va a hacer|hay|habra) (?:mucho |mucha |mas |menos )?(?:frio|calor|viento|sol|lluvia|nieve|tormenta|niebla)\b|'
        r'(?:que|cuanto) (?:frio|calor|viento) (?:hace|hara|hay|habra|va a hacer)\b|'
        r'(?:necesito|necesitare|llevo|llevar|debo llevar|deberia llevar|tengo que llevar|hace falta) (?:un |el )?paraguas\b|'
        r'(?:voy a necesitar|va a hacer falta) (?:un |el )?paraguas\b)', value))


def _weather_time(value: object, tz: ZoneInfo) -> str:
    if not isinstance(value, str):
        raise ValueError('missing weather time')
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz).isoformat()


def _weather_details(data: dict, *, index: int | None = None, count: int | None = None) -> dict:
    """Omit absent/malformed optional measurements instead of inventing values."""
    def sample(name):
        value = data.get(name)
        if index is not None:
            if not isinstance(value, list) or len(value) != count or len(value) > 192:
                return None
            return value[index]
        return value

    result = {}
    for source, target, minimum, maximum in (
        ('relative_humidity_2m', 'humidity', 0, 100),
        ('wind_speed_10m', 'wind_speed', 0, 500),
    ):
        value = sample(source)
        if _finite(value) and minimum <= value <= maximum:
            result[target] = value
    day = sample('is_day')
    if isinstance(day, bool):
        result['is_day'] = day
    elif _finite(day) and day in (0, 1):
        result['is_day'] = bool(day)
    return result


def _weather_daily(data: object) -> list[dict]:
    if not isinstance(data, dict):
        return []
    days, maxima, minima = (data.get(name) for name in ('time', 'temperature_2m_max', 'temperature_2m_min'))
    if not all(isinstance(values, list) for values in (days, maxima, minima)) or not 1 <= len(days) == len(maxima) == len(minima) <= 16:
        return []
    result, seen = [], set()
    for day, maximum, minimum in zip(days, maxima, minima):
        if not isinstance(day, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
            continue
        try:
            datetime.strptime(day, '%Y-%m-%d')
        except ValueError:
            continue
        if day in seen or not _finite(maximum) or not _finite(minimum) or not -100 <= minimum <= maximum <= 100:
            continue
        seen.add(day)
        result.append({'date': day, 'temperature_max': maximum, 'temperature_min': minimum})
    return result


async def _weather(now_ms: int, tz: ZoneInfo, transport, tomorrow: bool) -> dict:
    key = (transport, tz.key)
    cached = _weather_cache.get(key)
    if cached and time.monotonic() - cached[0] < _WEATHER_CACHE_SECONDS:
        action = cached[1]
    else:
        try:
            async with httpx.AsyncClient(transport=transport, timeout=5, trust_env=False, verify=verified_context(),
                                         follow_redirects=False) as client:
                response = await client.get(_WEATHER_URL, params={
                    'latitude': 40.322, 'longitude': -3.865,
                    'current': 'temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,precipitation,is_day',
                    'hourly': 'temperature_2m,weather_code,precipitation_probability,relative_humidity_2m,wind_speed_10m,is_day',
                    'daily': 'temperature_2m_max,temperature_2m_min',
                    'timezone': tz.key, 'forecast_days': 2,
                })
                response.raise_for_status()
                payload = response.json()
            current_data, hourly_data = payload['current'], payload['hourly']
            temperature, code = current_data['temperature_2m'], current_data['weather_code']
            if not _finite(temperature) or not _finite(code) or code not in _WEATHER_CODES:
                raise ValueError('invalid current weather')
            current = {'time': _weather_time(current_data['time'], tz),
                       'temperature': temperature, 'weather_code': int(code),
                       'condition': _WEATHER_CODES[code]}
            current.update(_weather_details(current_data))
            for source, target in (('apparent_temperature', 'feels_like'), ('precipitation', 'precipitation')):
                if _finite(current_data.get(source)):
                    current[target] = current_data[source]
            times, temperatures, codes = (hourly_data[name] for name in ('time', 'temperature_2m', 'weather_code'))
            if not all(isinstance(values, list) for values in (times, temperatures, codes)) or not len(times) == len(temperatures) == len(codes) or not 1 <= len(times) <= 192:
                raise ValueError('invalid hourly weather')
            probabilities = hourly_data.get('precipitation_probability', [])
            if not isinstance(probabilities, list):
                probabilities = []
            hourly = []
            now_hour = datetime.fromtimestamp(now_ms / 1000, tz).replace(minute=0, second=0, microsecond=0)
            for index, (hour, temperature, code) in enumerate(zip(times, temperatures, codes)):
                if not _finite(temperature) or not _finite(code) or code not in _WEATHER_CODES:
                    raise ValueError('invalid hourly sample')
                stamp = _weather_time(hour, tz)
                if datetime.fromisoformat(stamp) < now_hour:
                    continue
                item = {'time': stamp, 'temperature': temperature, 'weather_code': int(code),
                        'condition': _WEATHER_CODES[code]}
                item.update(_weather_details(hourly_data, index=index, count=len(times)))
                if index < len(probabilities) and _finite(probabilities[index]) and 0 <= probabilities[index] <= 100:
                    item['precipitation_probability'] = probabilities[index]
                hourly.append(item)
            if not hourly:
                raise ValueError('no upcoming forecast')
            action = {'type': 'weather', 'location': 'Móstoles', 'current': current,
                      'hourly': hourly[:48], 'daily': _weather_daily(payload.get('daily')),
                      'source': 'Open-Meteo', 'fetched_at_ms': now_ms}
        except httpx.TimeoutException:
            return _weather_unavailable('La consulta del tiempo ha tardado demasiado. Vuelve a intentarlo.')
        except httpx.HTTPError:
            return _weather_unavailable('No he podido conectar con Open-Meteo para consultar el tiempo de Móstoles. Vuelve a intentarlo.')
        except (ValueError, KeyError, TypeError, OverflowError):
            return _weather_unavailable('Open-Meteo no ha devuelto una previsión válida para Móstoles. Vuelve a intentarlo.')
        if len(_weather_cache) >= 8:
            oldest = min(_weather_cache, key=lambda item: _weather_cache[item][0])
            _weather_cache.pop(oldest, None)
        _weather_cache[key] = (time.monotonic(), action)
    if tomorrow:
        date = (datetime.fromtimestamp(now_ms / 1000, tz) + timedelta(days=1)).date()
        tomorrow_hours = [hour for hour in action['hourly'] if datetime.fromisoformat(hour['time']).date() == date]
        if not tomorrow_hours:
            return _weather_unavailable('La previsión recibida no incluye mañana. Vuelve a consultarlo más tarde.')
        temperatures = [hour['temperature'] for hour in tomorrow_hours]
        reply = f'Mañana en Móstoles se prevén entre {min(temperatures):g} y {max(temperatures):g} grados, según Open-Meteo.'
    else:
        current = action['current']
        reply = f'Ahora en Móstoles hay {current["temperature"]:g} grados y {current["condition"]}, según Open-Meteo.'
    # Callers can annotate their response without mutating cached samples.
    return _answer(reply, {**action, 'current': dict(action['current']),
                           'hourly': [dict(hour) for hour in action['hourly']],
                           'daily': [dict(day) for day in action['daily']]})


async def interpret_command(text: str, *, now_ms: int | None = None,
                            timezone: str = 'Europe/Madrid', transport=None) -> dict:
    """Interpret one Spanish intent, returning no action when clarification is needed.

    Bare spoken 1–12 hours require a daypart; numeric HH:MM uses a 24-hour
    clock. Absolute dates support today/tomorrow, and an unspecified day means
    the next occurrence. Durations are limited to one second through 365 days.
    No pending clarification state, recurring schedules or chained actions.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > 1500:
        return {'handled': False, 'reply': ''}
    original = re.sub(r'\s+', ' ', text).strip().strip('¿?¡!. ')
    normalized = _fold(original)
    # Remove only explicit assistant/politeness prefixes, preserving title case.
    prefix = re.match(r'^(?:(?:oye\s+)?bobik[, ]+)?(?:por favor[, ]+)?(?:(?:me\s+)?(?:puedes|podrias)\s+|quiero que\s+|necesito que\s+)?', normalized)
    original, normalized = original[prefix.end():], normalized[prefix.end():]
    suffix = re.search(r'[, ]+por favor$', normalized)
    if suffix:
        original, normalized = original[:suffix.start()], normalized[:suffix.start()]
    if re.fullmatch(r'atras|vuelve|volver|retrocede|vuelve atras|da un paso atras', normalized):
        return _answer('Volviendo a la pantalla anterior.', {'type': 'navigate', 'destination': 'back'})
    close_target = (r'(?:menu|menus|receta|recetas|buscador|chat|conversacion|ayuda|'
                    r'ajustes(?: de (?:voz|conexion|pantalla|sistema))?|configuracion|'
                    r'lista (?:de )?(?:la )?compra|busqueda(?: en internet)?|'
                    r'ventana(?: actual| (?:de |del )(?:la |el )?(?:buscador|busqueda|internet))?)')
    # A closing action followed by a synonymous return-home clause is one
    # navigation intent, not permission to execute arbitrary chained actions.
    closing = re.sub(r' y (?:vuelve|volver|regresa|ve) al inicio$', '', normalized)
    if re.fullmatch(
        r'(?:sal|salir)(?: (?:de|del) (?:este |esta |el |la |los |las )?(?:panel|' + close_target + r'))?|'
        r'(?:cierra|cerrar) (?:el |la |los |las |este |esta )?' + close_target, closing) or re.fullmatch(
        r'(?:vuelve|volver|regresa|ir|ve) (?:a|al) (?:la |el )?(?:inicio|pantalla principal|bobik)|inicio', normalized):
        return _answer('Volviendo al inicio.', {'type': 'navigate', 'destination': 'home'})
    if re.fullmatch(r'(?:(?:abre|abrir|muestra|muestrame) (?:el )?|(?:vuelve|volver|regresa|ve) al )?menu(?: principal)?', normalized):
        return _answer('Abriendo el menú principal.', {'type': 'navigate', 'destination': 'menu'})
    opened = re.fullmatch(
        r'(?:(?:abre|abrir|muestra|muestrame|ver|entra|entrar)(?: (?:en|a))?|'
        r'(?:ve|ir|vuelve|volver|regresa) (?:a|al)) (?:el |la |los |las )?(.+)', normalized)
    destination = opened[1] if opened else normalized
    settings_destinations = (
        (r'(?:ajustes|configuracion|opciones)(?: (?:de|para) (?:bobik|la app|la aplicacion))?', 'settings', 'los ajustes de BOBIK'),
        (r'(?:ajustes|configuracion|opciones) (?:de |del )?(?:voz|audio|microfono)', 'voice_settings', 'los ajustes de voz'),
        (r'(?:ajustes|configuracion|opciones) (?:de )?(?:conexion|red|wifi)', 'connection_settings', 'los ajustes de conexión'),
        (r'(?:ajustes|configuracion|opciones) (?:de )?pantalla', 'display_settings', 'los ajustes de pantalla'),
        (r'(?:ajustes|configuracion|opciones) (?:de )?sistema', 'system_settings', 'los ajustes de sistema'),
        (r'(?:ajustes|configuracion|posicion|ubicacion) (?:de )?(?:los )?botones(?: fisicos)?', 'button_settings', 'las indicaciones de botones'),
    )
    for pattern, target, label in settings_destinations:
        if re.fullmatch(pattern, destination):
            return _answer(f'Abriendo {label}.', {'type': 'navigate', 'destination': target})
    if opened:
        extra_screens = {
            'voz': ('voice_settings', 'los ajustes de voz'),
            'microfono': ('voice_settings', 'los ajustes de voz'),
            'botones': ('button_settings', 'las indicaciones de botones'),
            'botones fisicos': ('button_settings', 'las indicaciones de botones'),
            'modo live': ('live_settings', 'los ajustes de Live'),
            'live': ('live_settings', 'los ajustes de Live'),
            'conversar': ('chat', 'la conversación'),
            'conversacion': ('chat', 'la conversación'),
            'chat': ('chat', 'la conversación'),
        }
        if destination in extra_screens:
            target, label = extra_screens[destination]
            return _answer(f'Abriendo {label}.', {'type': 'navigate', 'destination': target})
        # Existing "abre mis avisos/recetas" contracts are kept below/in the
        # recipe parser; these aliases cover navigation-style verbs.
        if normalized.startswith(('entra ', 'entrar ', 've ', 'ir ', 'vuelve ', 'volver ', 'regresa ')):
            if re.fullmatch(r'(?:mis |las )?recetas(?: guardadas)?', destination):
                return _answer('Abriendo tus recetas.', {'type': 'navigate', 'destination': 'recipes'})
            if re.fullmatch(r'(?:mis |los )?(?:avisos|recordatorios|temporizadores)|(?:mi |la )?agenda|(?:mis |las )?alarmas', destination):
                return _answer('Abriendo tus avisos.', {'type': 'navigate', 'destination': 'agenda'})
    hands_free = re.fullmatch(r'(activa|activar|habilita|habilitar|enciende|pon|desactiva|desactivar|deshabilita|apaga|quita) (?:el |los )?(?:modo )?manos libres', normalized)
    if hands_free:
        enabled = hands_free[1] in ('activa', 'activar', 'habilita', 'habilitar', 'enciende', 'pon')
        return _answer('El móvil comprobará el modo manos libres.', {'type': 'navigate', 'destination': 'hands_free_on' if enabled else 'hands_free_off'})
    awake = re.fullmatch(r'(activa|activar|habilita|enciende|desactiva|desactivar|deshabilita|apaga|quita) (?:la )?pantalla siempre encendida', normalized)
    if awake:
        enabled = awake[1] in ('activa', 'activar', 'habilita', 'enciende')
        return _answer('El móvil comprobará el ajuste de pantalla.', {'type': 'navigate', 'destination': 'screen_awake_on' if enabled else 'screen_awake_off'})
    if re.fullmatch(r'ayuda|(?:abre|muestra|muestrame|necesito) (?:la )?ayuda|que puedes hacer|como te uso|como te manejo', normalized):
        return _answer('Puedes hablar con Vol más y volver al inicio manteniendo Vol menos. Di tiempo, mis recetas, busca en internet, pon un temporizador o nueva conversación.', {'type': 'help'})
    if re.fullmatch(r'repite|repetir|(?:repite|repetir|lee|vuelve a leer) (?:la |tu )?(?:ultima )?respuesta|repite lo ultimo', normalized):
        return _answer('Repitiendo la última respuesta.', {'type': 'repeat_response'})
    if re.fullmatch(r'nueva conversacion|(?:empieza|inicia|abre|empezar) (?:una )?(?:nueva conversacion|conversacion nueva)|(?:olvida|reinicia|limpia) (?:el |la )?(?:contexto|conversacion)', normalized):
        return _answer('Empezamos una nueva conversación.', {'type': 'new_conversation'})
    if re.fullmatch(r'que hora es|dime (?:la )?hora|que dia es(?: hoy)?|que fecha es(?: hoy)?|dime (?:la )?fecha', normalized):
        try:
            instant = datetime.fromtimestamp((now_ms if now_ms is not None else int(time.time() * 1000)) / 1000, ZoneInfo(timezone))
        except (ZoneInfoNotFoundError, ValueError, TypeError, OverflowError):
            return _answer('No puedo leer la fecha del sistema. Revisa la hora y zona horaria del PC.')
        if 'hora' in normalized:
            return _answer(f'Son las {instant:%H:%M}.')
        weekdays = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
        months = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
        return _answer(f'Hoy es {weekdays[instant.weekday()]}, {instant.day} de {months[instant.month - 1]} de {instant.year}.')
    if re.fullmatch(
        r'(?:(?:abre|abrir|muestra|muestrame|ensena|ensename|ver|consulta) (?:mi |mis |la |las |los )?)?'
        r'(?:agenda|avisos|alarmas|temporizadores|recordatorios)(?: pendientes)?|'
        r'que (?:avisos|alarmas|temporizadores|recordatorios) (?:tengo|hay)(?: pendientes)?', normalized):
        return _answer('Abriendo tus avisos del móvil.', {'type': 'agenda'})
    if re.fullmatch(r'(?:cierra|cerrar|oculta|quitar|quita) (?:el |la )?(?:panel|tiempo|prevision|agenda)|vuelve a (?:la )?(?:cara|inicio)', normalized):
        return _answer('Panel cerrado.', {'type': 'close_panel'})
    # Whisper sometimes hears «tempo» in this unambiguous weather question.
    # Keep the correction scoped so a musical tempo stays ordinary conversation.
    normalized = re.sub(r'^(?:dime|saber|quiero saber|necesito saber) (?=(?:que|cual|como|si|la temperatura|el tiempo|la prevision|el pronostico)\b)', '', normalized)
    normalized = re.sub(r'^si (?=(?:(?:hoy|manana) )?(?:va a llover|llovera|hace frio|hace calor)\b)', '', normalized)
    normalized = re.sub(r'^que tempo (?=(?:hace|hay|hara|va a hacer)\b)', 'que tiempo ', normalized)
    normalized = re.sub(r'^como (?:esta|estara) (?:el )?(?=(?:tiempo|clima)\b)', '', normalized)
    # Search/display verbs only become weather requests with an explicit weather
    # subject. Other search/display questions keep their conversational meaning.
    display_weather = re.fullmatch(
        r'(?:muestra(?:me)?|ensena(?:me)?|mostrar(?:me)?|ensenar(?:me)?|busca(?:me)?|buscar(?:me)?|dime) (?:el )?'
        r'((?:tiempo|clima|temperatura|pronostico(?: del tiempo)?|prevision(?: meteorologica| del tiempo)?|humedad|sensacion termica)\b.*)', normalized)
    if display_weather:
        normalized = 'consulta ' + display_weather[1]
    weather = _weather_question(normalized)
    if re.match(r'^(?:no|nunca|jamas|evita|busca|buscar|investiga|explica\w*|dime como|que significa|traduce|escribe|imagina|simula|muestra\w*|ensena\w*|cuanto cuesta|precio|si\b)', normalized) or (normalized.startswith('como ') and not weather):
        return {'handled': False, 'reply': ''}
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    scheduling = bool(_SCHEDULE.match(normalized) or re.match(r'^(?:recuerdame|recordarme|despiertame|despertarme)\b', normalized))
    if weather or scheduling:
        try:
            tz = ZoneInfo(timezone)
            now = datetime.fromtimestamp(now_ms / 1000, tz)
        except (ZoneInfoNotFoundError, ValueError, TypeError, OverflowError):
            reply = 'No puedo interpretar la zona horaria o la fecha actual. Revisa la configuración del móvil.'
            return _weather_unavailable(reply) if weather and not scheduling else _answer(reply)
        if scheduling:
            return _schedule(normalized, original, now)
        normalized = re.sub(r'\b(?:ahora mismo|en este momento|actualmente)\b', 'ahora', normalized)
        normalized = re.sub(r'\s*[,;]\s*', ' ', normalized)
        # The backend intentionally has no geocoding or arbitrary location input.
        if re.search(r'\ben (?!mostoles\b|este momento\b|la calle\b|el exterior\b)\w+|\b(?:tiempo|clima|temperatura|pronostico|prevision(?: meteorologica)?) (?:de|para) (?!mostoles\b|hoy\b|manana\b|ahora\b|esta\b|las\b)\w+', normalized) or re.search(r'\b(?:pasado manana|semana|mes|ano|ayer)\b|\d{1,2}[/.-]\d', normalized):
            return _weather_unavailable('Puedo consultar el tiempo actual y la previsión de hoy y mañana en Móstoles. ¿Qué necesitas saber?')
        if re.search(r'\b(?:y (?:pon|crea|abre|programa)|temperatura (?:corporal|del horno|de coccion))\b', normalized):
            return _weather_unavailable('¿Quieres el tiempo actual o la previsión de hoy o mañana en Móstoles?')
        return await _weather(now_ms, tz, transport, bool(re.search(r'\bmanana\b', normalized)))
    volume_verbs = r'(?:sube(?:me)?|baja(?:me)?|aumenta(?:me)?|reduce(?:me)?|disminuye(?:me)?|(?:subir|bajar|aumentar|reducir|disminuir)(?:me)?)'
    volume = re.match(r'^(' + volume_verbs + r')\b', normalized)
    if volume and 'volumen' in normalized:
        if not re.fullmatch(volume_verbs + r' (?:un poco )?(?:el )?volumen(?: (?:del movil|del telefono))?(?: un poco)?', normalized):
            return _answer('Puedo subir o bajar el volumen del móvil un paso. Dime «sube el volumen» o «baja el volumen».')
        direction = 'up' if volume[1].startswith(('sube', 'subir', 'aumenta')) else 'down'
        return _answer('El móvil subirá el volumen un paso.' if direction == 'up' else 'El móvil bajará el volumen un paso.',
                       {'type': 'volume', 'direction': direction, 'steps': 1})
    live = re.fullmatch(r'(?:(?:activa|activar|pon|poner|cambia|cambiar|desactiva|desactivar|apaga|sal de)\s+)?(?:el\s+)?(?:(?:modo\s+)?live|modo(?=\s+(?:automatico|auto)\b))(?:\s+(?:(?:en|de)\s+)?(?:modo\s+)?(automatico|auto|seguimiento|follow[ _-]?up|apagado|off))?', normalized)
    if live:
        if normalized.startswith(('desactiva', 'apaga', 'sal de')) or live[1] in ('apagado', 'off'):
            mode = 'off'
        elif live[1] in ('automatico', 'auto'):
            mode = 'auto'
        elif live[1]:
            mode = 'follow_up'
        else:
            mode = 'follow_up'
        labels = {'off': 'desactivará Live', 'auto': 'activará Live automático',
                  'follow_up': 'activará Live de seguimiento'}
        return _answer(f'El móvil {labels[mode]}.', {'type': 'live', 'mode': mode})
    if re.match(r'^(?:(?:activa|activar|pon|poner|cambia|cambiar|desactiva|desactivar|apaga|sal de)\s+)(?:el\s+)?(?:modo\s+)?live\b', normalized):
        return _answer('Di «modo Live automático», «modo Live seguimiento» o «desactiva Live».')
    return {'handled': False, 'reply': ''}
