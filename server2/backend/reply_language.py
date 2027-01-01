"""Local, best-effort language gate for complete model replies.

The bundled langid model runs on CPU; no text, model or telemetry is sent over
the network. This is a prose check, not a proof of language: names and very
short utterances are inherently ambiguous. Check before publishing a reply.
"""
import re
from threading import Lock


_identifier = None
_identifier_lock = Lock()
_WORDS = re.compile(r"[^\W\d_]+(?:[’'][^\W\d_]+)*", re.UNICODE)
_CYRILLIC = re.compile(r"[\u0400-\u04ff]")
_UK_LETTERS = re.compile(r"[іїєґ]", re.I)
_RU_LETTERS = re.compile(r"[ыэёъ]", re.I)
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", re.I)
_QUOTED = re.compile(r'«([^»\n]+)»|“([^”\n]+)”|"([^"\n]+)"|`([^`\n]+)`')
_NEUTRAL = frozenset('bobik kyiv kiev roman android windows linux nvidia openai gemini '
                     'nemotron llama mistral qwen ollama python javascript github api '
                     'usb wifi wi fi bluetooth tab space enter escape shift ctrl alt pc '
                     'ok okay json http https'.split())
_ES_SHORT = frozenset('hola respuesta parcial listo lista vale bien sí si no gracias '
                      'perfecto entendido conectando conectado desconectado escuchando '
                      'adelante claro correcto hecho error cancelado guardado activado '
                      'desactivado ayuda perdón perdona atención espera continúa continuar '
                      'reintenta detenido disponible preparado preparada pausa silencio '
                      'soy puedo puedes pulsa presiona abre cierra enciende apaga'.split())
_ES_SHORT_PHRASES = frozenset({'ahora vuelvo', 'qué necesitas', 'hasta luego',
                                'buenas noches'})
_UK_SHORT = frozenset('привіт вітаю відповідь готово готовий готова так ні дякую гаразд '
                      'добре зрозуміло помилка слухаю зачекай продовжуй збережено '
                      'підключено вимкнено увімкнено скасовано стоп вперед назад '
                      'пауза допомога слухати натисни відкрий закрий'.split())
# Single-word classifier results are often just priors. Explicit common foreign
# utterances keep that ambiguity from admitting ordinary greetings/instructions.
_FOREIGN_SHORT = frozenset('hello hi thanks thank ready goodbye please yes sorry welcome listens focuses '
                           'input controls click press you your this that english '
                           'bonjour merci salut veuillez vous votre cliquez appuyez '
                           'français oui non hallo danke bitte ja nein drücken sie ihre ich und ist '
                           'öffnen deutsch obrigado obrigada olá você voces vocês '
                           'pressione botão botões seu sua sim português привет здравствуйте '
                           'спасибо пожалуйста нажмите нажми чтобы сейчас если хорошо '
                           'нет это русский'.split())


def _rank(text):
    global _identifier
    # langid caches mutable feature state internally. Serialize initialization
    # and inference so callers from multiple request threads share one model.
    with _identifier_lock:
        if _identifier is None:
            from langid.langid import LanguageIdentifier, model
            _identifier = LanguageIdentifier.from_modelstring(model, norm_probs=False)
        return _identifier.rank(text)


def _identifier_only(text):
    tokens = re.findall(r"[\w./:+-]+", text, re.UNICODE)
    if not tokens:
        return True
    for token in tokens:
        word = token.casefold()
        if word in _FOREIGN_SHORT or word in _ES_SHORT or word in _UK_SHORT:
            return False
        if word in _NEUTRAL or not any(c.isalpha() for c in token):
            continue
        if _CYRILLIC.search(token):
            return False
        if any(c.isdigit() for c in token) or any(c in token for c in '/_:+-'):
            continue
        if token.isupper() or (len(tokens) <= 3 and token.istitle()):
            continue
        return False
    return True


def _segment_allowed(text, target):
    words = [word.casefold() for word in _WORDS.findall(text)]
    if not words:
        return True
    if _identifier_only(text):
        return True
    if target == 'es' and _CYRILLIC.search(text):
        return False
    if target == 'uk' and _RU_LETTERS.search(text):
        return False
    meaningful = [word for word in words if word not in _NEUTRAL]
    if not meaningful:
        return True
    if len(meaningful) <= 5 and any(word in _FOREIGN_SHORT for word in meaningful):
        return False
    if target == 'es' and ' '.join(meaningful) in _ES_SHORT_PHRASES:
        return True
    short_words = _ES_SHORT if target == 'es' else _UK_SHORT
    if len(meaningful) <= 3 and any(word in short_words for word in meaningful):
        # Do not let a Spanish greeting authorize a Ukrainian/English sentence.
        other = [word for word in meaningful if word not in short_words]
        if not other or all(word in _NEUTRAL for word in other):
            return True
    ranking = _rank(text)
    best, best_score = ranking[0]
    if best == target:
        return True
    scores = dict(ranking)
    gap = best_score - scores[target]
    if target == 'es':
        # Short Spanish text often ties the English prior ("Hola, Roman").
        if len(meaningful) <= 3 and gap <= 3 and any(word in short_words for word in meaningful):
            return True
        # Closely related languages sometimes win on a short technical phrase.
        return best in {'ca', 'gl', 'an'} and gap <= 3
    if not _CYRILLIC.search(text):
        return False
    # Ukrainian's distinguishing letters help with short UI labels. Russian
    # paragraphs are still checked separately, and Russian-only letters fail.
    return bool(_UK_LETTERS.search(text)) and best in {'ru', 'be', 'bg'} and gap <= 6


def _contextual_segment_allowed(text, target, context):
    """Resolve short, ambiguous fragments using bounded neighboring prose.

    Ingredient quantities and terse steps often have too little evidence for
    langid alone. Context may break that tie, but cannot override a clear
    foreign sentence or incompatible script.
    """
    words = [word.casefold() for word in _WORDS.findall(text)
             if word.casefold() not in _NEUTRAL]
    if not words or len(words) > 7 or any(word in _FOREIGN_SHORT for word in words):
        return False
    if target == 'es' and _CYRILLIC.search(text):
        return False
    if target == 'uk' and (not _CYRILLIC.search(text) or _RU_LETTERS.search(text)):
        return False
    ranking = _rank(text)
    best, score = ranking[0]
    gap = score - dict(ranking)[target]
    # Ukrainian/Russian fragments share most letters. A small score gap is
    # necessary even when the surrounding Ukrainian is unambiguous.
    limit = 3 if target == 'uk' or best in {'en', 'fr', 'de', 'pt', 'it', 'ru', 'uk'} else 15
    return gap <= limit and _rank(context)[0][0] == target


def _spanish_quotes_in_ukrainian(text):
    outside = _QUOTED.sub(' ', text)
    if len(_CYRILLIC.findall(outside)) < 8 or not _segment_allowed(outside, 'uk'):
        return text

    rejected = False

    def replace(match):
        nonlocal rejected
        quote = next(value for value in match.groups() if value is not None)
        if _segment_allowed(quote, 'es'):
            return ' '
        if not _segment_allowed(quote, 'uk'):
            rejected = True
        return match.group()

    cleaned = _QUOTED.sub(replace, text)
    return None if rejected else cleaned


def reply_language_allowed(text, target):
    """Whether complete reply prose is compatible with selected ``es``/``uk``.

    URLs, model IDs and names are language-neutral. Ukrainian explanations may
    quote Spanish voice commands. Paragraphs and sentences are checked apart
    so a long correct introduction cannot hide a foreign-language continuation.
    Dependency/inference errors propagate to the caller instead of allowing an
    unchecked answer. Unknown target values fail closed.
    """
    if target not in {'es', 'uk'} or not isinstance(text, str):
        return False
    cleaned = _URL.sub(' ', text)
    cleaned = re.sub(r'\[([^\]]+)\]\([^\s)]+\)', r'\1', cleaned)
    if target == 'uk':
        cleaned = _spanish_quotes_in_ukrainian(cleaned)
        if cleaned is None:
            return False
        # Technical Latin names are common inside Ukrainian prose. A complete
        # English phrase between Cyrillic words is still a language switch.
        for latin_run in re.split(r'[\u0400-\u04ff]+', cleaned):
            if re.search(r'[A-Za-zÀ-ÿ]', latin_run) and not _segment_allowed(latin_run, 'uk'):
                return False
    segments = re.split(r'(?:\r?\n)+|(?<=[.!?;])\s+', cleaned)
    body_consistent = None
    for index, segment in enumerate(segments):
        # Bound feature extraction and detect switches inside unusually long
        # unpunctuated paragraphs as well as ordinary sentence boundaries.
        tokens = segment.split()
        for offset in range(0, len(tokens), 50):
            # Keep enough preceding context in a short final window; checking
            # an isolated trailing article would create avoidable false rejects.
            start = min(offset, max(0, len(tokens) - 20))
            if not _segment_allowed(' '.join(tokens[start:offset + 50]), target):
                if len(tokens) > 7:
                    return False
                if body_consistent is None:
                    ranking = _rank(cleaned)
                    body_consistent = (ranking[0][0] == target and
                                       ranking[0][1] - ranking[1][1] >= 3)
                if not body_consistent:
                    return False
                before = ' '.join(segments[:index]).split()[-30:]
                after = ' '.join(segments[index + 1:]).split()[:30]
                context = ' '.join(before + tokens + after)
                if not _contextual_segment_allowed(segment, target, context):
                    return False
    return True
