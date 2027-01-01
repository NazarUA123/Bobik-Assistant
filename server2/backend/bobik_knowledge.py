"""Versioned, local BOBIK instructions shared by every conversation provider."""
from functools import lru_cache
from pathlib import Path
import re


GUIDE_VERSION = '1.0.0'
GUIDE_PATH = Path(__file__).resolve().parents[1] / 'skills' / 'bobik-guide' / 'SKILL.md'


@lru_cache(maxsize=1)
def load_guide():
    # A fixed application-owned file: never load instructions from chat, URLs,
    # database content, or a path supplied by a client. Missing packaging fails
    # at startup rather than silently running an assistant without its guide.
    raw = GUIDE_PATH.read_text(encoding='utf-8')
    front, body = raw.split('\n---\n', 1)
    if not front.startswith('---\n') or not body.strip() or len(raw) > 24000:
        raise ValueError('Guía BOBIK inválida')
    return body.strip()


def guide_for_turn(guide, message, history=()):
    """Keep platform controls disjoint when the user named one device.

    The full versioned guide remains loaded locally. We omit the opposite
    platform's controls from this turn, so a phone support question cannot
    accidentally inherit the web's F9 shortcut. Cross-platform questions retain
    both; a short follow-up can inherit the latest stated device.
    """
    def platform(text):
        phone = bool(re.search(r'\b(?:zte|android|móvil|movil|teléfono|telefono)\b|телефон|мобіл|андроїд', text, re.I))
        web = bool(re.search(r'\b(?:web|navegador|teclado|keyboard|browser)\b|браузер|клавіатур', text, re.I))
        return phone, web

    phone, web = platform(message)
    if not (phone or web):
        for turn in reversed(history):
            if turn.get('role') == 'user' and turn.get('status', 'complete') == 'complete':
                phone, web = platform(turn.get('content', ''))
                if phone or web:
                    break
    sections = re.split(r'(?=^## )', guide, flags=re.M)
    topics = []
    for pattern, title in (
        (r'calend|календар|зустріч', '## Google Calendar'),
        (r'sincr|compart|aparec|синхрон|з’яв|з\x27яв', '## Datos y sincronización'),
        (r'modelo|nemotron|модел|implement|програм', '## Modelo y cambios'),
    ):
        if re.search(pattern, message, re.I):
            topics.append(title)
    if re.search(r'no molestar|morado|фіолетов|пурпур|do not disturb', message, re.I):
        # Troubleshooting a sleeping cat needs the wake combination, not nearby
        # instructions for returning Home. Retrieve just this procedure.
        relevant = [section for section in sections if not section.startswith('## ')
                    or section.startswith('## Acciones y contexto')
                    or section.startswith('## No molestar') and
                    (phone == web or ('Android' in section.split('\n', 1)[0]) == phone)]
    elif topics:
        relevant = [section for section in sections if not section.startswith('## ')
                    or section.startswith('## Acciones y contexto') or section.startswith(tuple(topics))]
    elif phone != web:
        opposite = ('## Web en casa', '## No molestar web') if phone else ('## Móvil Android', '## No molestar Android')
        relevant = [section for section in sections if not section.startswith(opposite)]
    else:
        return guide
    if phone == web:
        return ''.join(relevant).strip()
    focus = ('Plataforma de los controles de este turno: Android, con botones físicos de volumen; '
             'los atajos del teclado web no se aplican al teléfono.' if phone else
             'Plataforma de los controles de este turno: web, con teclado; los botones físicos del móvil no se aplican al navegador.')
    return ''.join(relevant).strip() + '\n\n' + focus


def resolve_reply_language(language, message, history=()):
    """Two reply languages only; auto maps other languages to Spanish.

    Cyrillic input maps to Ukrainian (including Russian input), never Russian.
    Short neutral acknowledgements inherit the latest complete user turn.
    This is a reply policy, not a replacement for Whisper language detection.
    """
    if language in ('es', 'uk'):
        return language
    text = message.casefold().strip()
    # Honour explicit switches in automatic mode, including Latin requests for
    # Ukrainian and Cyrillic requests for Spanish. Other languages cannot be set.
    switches = list(re.finditer(
        r'(?:en|in|на|говори|відповідай|розмовляй|habla|responde)\s+'
        r'(?:idioma\s+)?(ucraniano|українськ\w*|ukrainian|español|espanol|іспанськ\w*|spanish)\b', text))
    if switches:
        target = switches[-1][1]
        return 'uk' if target.startswith(('ucran', 'україн', 'ukrain')) else 'es'
    if re.search(r'[\u0400-\u04ff]', text):
        return 'uk'
    if re.search(r'[^\W\d_]', text) and text.strip(' .,!?:;') not in {'ok', 'okay', 'bobik'}:
        return 'es'
    for turn in reversed(history):
        if turn.get('role') == 'user' and turn.get('status', 'complete') == 'complete':
            previous = turn.get('content', '')
            if previous.strip() and previous != message:
                return resolve_reply_language('auto', previous)
    return 'es'


def language_instruction(language, message, history=()):
    selected = resolve_reply_language(language, message, history)
    prefix = (
        'Idiomas de salida permitidos: solo español o ucraniano. '
        'No respondas en ruso, inglés ni otros idiomas, aunque te lo pidan. '
        'Se conservan nombres propios, URLs, claves de formatos estructurados y, al explicar controles, etiquetas de interfaz y órdenes españolas exactas reconocidas. '
    )
    if language == 'auto':
        prefix += 'Modo automático: idioma del último mensaje entre español y ucraniano; otros idiomas usan español. '
    if selected == 'uk':
        return prefix + 'Відповідай українською мовою природно, коротко та зрозуміло. Пояснення мають бути українською; точні назви елементів та іспанські команди можна цитувати без перекладу.'
    return prefix + 'Responde en español de forma natural, breve y directa. Toda la respuesta debe estar en español.'


def factual_reply(message, state, language):
    """Answer narrow product facts from application-owned data, never guesses.

    General conversation and instructions still use the selected model. These
    support answers deliberately do not claim to execute any application action.
    Do not infer current account state from conversation history.
    """
    text = message.casefold()
    ukrainian = language == 'uk'
    facts = []
    identity = re.search(
        r'(?:tu|su) modelo|modelo.{0,35}(?:usas|utilizas|actual|exacto|seleccionado)|'
        r'identificador.{0,25}modelo|яка (?:в тебе|у тебе|зараз у бобіка) модель|'
        r'яку модель.{0,25}використовуєш|'
        r'ідентифікатор.{0,25}модел|тво[яєї].{0,10}модел|(?:eres|usas|utilizas) nemotron|'
        r'tu proveedor|proveedor.{0,25}(?:de ia|usas)|твій провайдер', text)
    implementation = (re.search(r'(?:puedes|puede|podrías|podrias).{0,25}(?:implementar|programar|modificar)|'
                                r'можеш.{0,25}(?:змін|програм|реаліз)', text)
                      and re.search(r'\bapp\b|aplicaci[oó]n|servidor|bobik|застосун|додат|сервер|бобік', text))
    if identity:
        facts.append((f"Налаштована модель цього чату: {state['model']}; провайдер: {state['provider']}."
                      if ukrainian else
                      f"Modelo configurado para este chat: {state['model']}; proveedor: {state['provider']}."))
    if identity or implementation:
        facts.append('З цього чату я не можу змінювати застосунок чи сервер. Автоматичні зміни через Nemotron Ultra ще не реалізовано.'
                     if ukrainian else
                     'No puedo implementar cambios en la aplicación ni en el servidor desde este chat. Las implementaciones automáticas mediante Nemotron Ultra siguen pendientes.')
    calendar = bool(re.search(r'google.{0,10}calendar|calendar.{0,15}google|календар.{0,15}google', text))
    if calendar:
        status = state.get('google_calendar')
        if isinstance(status, dict):
            connected, configured = status.get('connected'), status.get('configured')
            if connected is True:
                facts.append('Google Calendar зараз підключено.' if ukrainian else 'Google Calendar está conectado ahora.')
            elif connected is False:
                facts.append('Google Calendar зараз не підключено.' if ukrainian else 'Google Calendar no está conectado ahora.')
            else:
                facts.append('Не вдалося перевірити підключення Google Calendar.' if ukrainian else 'No he podido comprobar la conexión de Google Calendar.')
            if configured is False:
                facts.append('Спочатку налаштуй підключення облікового запису в налаштуваннях сервера.' if ukrainian else 'Falta configurar el cliente OAuth en los ajustes del servidor.')
        else:
            facts.append('Не вдалося перевірити підключення Google Calendar.' if ukrainian else 'No he podido comprobar la conexión de Google Calendar.')
        facts.append('У вебверсії відкрий Agenda (Alt+5): доступний лише перегляд основного календаря на наступні 90 днів. Створювати чи змінювати події та читати їх із цього чату неможливо. Підключення виконується в Ajustes на http://localhost:3000 на сервері. Календар Android із Google не синхронізується.'
                     if ukrainian else
                     'En la web, abre Agenda (Alt+5): solo permite lectura del calendario principal durante los próximos 90 días. No puedo crear ni modificar citas ni leer sus eventos desde este chat. La conexión se hace en Ajustes de http://localhost:3000 en el servidor. La agenda Android no se sincroniza con Google.')
    phone = re.search(r'android|zte|móvil|movil|teléfono|telefono|телефон|мобіл', text)
    web = re.search(r'\bweb\b|\bpc\b|navegador|веб|браузер|комп.ютер', text)
    data = re.search(r'receta|compra|aviso|lista|рецепт|покуп|спис|нагадув', text)
    sync = re.search(r'sincr|compart|aparec|automát|automat|синхрон|з’яв|з\x27яв|автомат', text)
    if phone and web and data and sync:
        facts.append('Дані Android зберігаються окремо на телефоні: рецепти, покупки та нагадування автоматично у вебверсії не з’являються. Дані вебверсії спільні лише для спарених браузерів через сервер. Перенесення чи експорту між Android і вебверсією в BOBIK ще немає.'
                     if ukrainian else
                     'No se sincronizan automáticamente: las recetas, la compra y los avisos de Android permanecen en el móvil. Los datos web se comparten entre navegadores emparejados mediante el servidor. BOBIK todavía no tiene una función de transferencia ni exportación entre Android y la web.')
    return ' '.join(facts) if facts else None
