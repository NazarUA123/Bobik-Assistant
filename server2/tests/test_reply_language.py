"""The reply gate uses only langid's installed local model, without providers."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.reply_language import reply_language_allowed


@pytest.mark.parametrize('target,text', [
    ('es', 'Hola'), ('es', 'Respuesta'), ('es', 'parcial'), ('es', 'Listo'),
    ('es', 'Hola, Roman.'), ('es', 'De acuerdo.'), ('es', 'No puedo.'),
    ('es', 'F2 escucha; F3 enfoca el cuadro de mensaje. Usa Tab/Espacio para activar los controles.'),
    ('es', 'Pulsa el botón del micrófono y habla cuando el gato esté escuchando.'),
    ('es', 'Puedes elegir NVIDIA Nemotron o Qwen3-30B. La configuración se guarda en este equipo.'),
    ('es', 'Consulta https://example.com/english/help para abrir la guía.'),
    ('uk', 'Привіт! Натисни кнопку, щоб продовжити.'),
    ('uk', 'Готово'), ('uk', 'Дякую!'), ('uk', 'Так.'),
    ('uk', 'Перевір з’єднання телефона з комп’ютером та спробуй ще раз.'),
    ('uk', 'Для ввімкнення світла скажи «enciende las luces». Потім перевір стан автомобіля.'),
    ('uk', 'Скажи "apaga el motor", щоб зупинити двигун.'),
    ('uk', 'Команда `enciende luces` вмикає світло автомобіля.'),
    ('uk', 'Вибери модель NVIDIA Nemotron або Qwen3-30B та збережи налаштування.'),
    ('uk', 'Натисни обох кнопок гучності одночасно: **Volume+ і Volume−**. Це одразу розбудить кітка Бобіка.'),
    ('uk', 'Докладніше: https://example.com/english/instructions'),
])
def test_accepts_selected_language(target, text):
    assert reply_language_allowed(text, target)


@pytest.mark.parametrize('text', [
    'Ahora vuelvo.', '¿Qué necesitas?', 'Hasta luego.', 'Buenas noches.',
    'Todo va bien.', 'Aquí tienes.', 'Un momento, por favor.',
])
def test_accepts_normal_short_spanish_replies(text):
    assert reply_language_allowed(text, 'es')


@pytest.mark.parametrize('separator', [' ', '\n'])
@pytest.mark.parametrize('target,parts', [
    ('es', ['Arroz con verduras.', '160 g de arroz.', '1 zanahoria.',
            '400 ml de agua.', 'Corta la zanahoria.',
            'Cuece con el arroz durante 18 minutos.']),
    ('uk', ['Рис з овочами.', '160 г рису.', '1 морква.', '400 мл води.',
            'Наріж моркву.', 'Вари з рисом протягом 18 хвилин.']),
])
def test_short_recipe_fragments_use_neighboring_context(target, parts, separator):
    assert reply_language_allowed(separator.join(parts), target)


@pytest.mark.parametrize('target,good,bad', [
    ('es', 'Corta las verduras y cuece el arroz durante dieciocho minutos.',
     'F2 listens; F3 focuses the message input. Use Tab/Space to activate controls.'),
    ('es', 'Corta las verduras y cuece el arroz durante dieciocho minutos.',
     'Open the door.'),
    ('uk', 'Наріж моркву та вари разом з рисом протягом вісімнадцяти хвилин.',
     'Варите рис десять минут.'),
    ('uk', 'Наріж моркву та вари разом з рисом протягом вісімнадцяти хвилин.',
     'Рис готов к подаче.'),
    ('uk', 'Наріж моркву та вари разом з рисом протягом вісімнадцяти хвилин.',
     'Сначала промой рис.'),
])
@pytest.mark.parametrize('separator', [' ', '\n\n'])
def test_recipe_context_does_not_authorize_foreign_steps(target, good, bad, separator):
    assert not reply_language_allowed((good + ' ') * 4 + separator + bad, target)


@pytest.mark.parametrize('target', ['es', 'uk'])
@pytest.mark.parametrize('text', ['', '123', 'F2', 'Kyiv', 'BOBIK', 'Qwen3-30B',
                                  'nvidia/nemotron-3-nano-30b-a3b', 'https://example.com/help'])
def test_identifiers_and_names_are_neutral(target, text):
    assert reply_language_allowed(text, target)


@pytest.mark.parametrize('text', [
    'F2 listens; F3 focuses the message input. Use Tab/Space to activate controls.',
    'Hello, I can help you configure your car. Press the microphone button to begin.',
    'Привет! Нажмите кнопку микрофона, чтобы начать разговор с автомобилем.',
    'Bonjour ! Vous pouvez appuyer sur le bouton pour commencer la conversation.',
    'Hallo! Drücken Sie die Taste, um das Mikrofon zu aktivieren.',
    'Obrigado pela sua pergunta. Você pode pressionar o botão para começar.',
    'Hello', 'Thank you', 'Bonjour', 'Danke', 'Obrigado', 'Привет', 'Oui', 'Ja', 'Sim',
])
@pytest.mark.parametrize('target', ['es', 'uk'])
def test_rejects_other_languages(target, text):
    assert not reply_language_allowed(text, target)


@pytest.mark.parametrize('target,good,bad', [
    ('es', 'Puedes abrir la configuración y elegir el micrófono del ordenador.',
     'The microphone is ready. Click the button to start listening.'),
    ('es', 'La respuesta está preparada para que puedas continuar.',
     'Вы можете нажать кнопку и начать разговор.'),
    ('uk', 'Натисни кнопку та дочекайся, поки кіт почне слухати.',
     'Нажмите кнопку и подождите, пока кот начнет слушать.'),
    ('uk', 'Натисни кнопку та дочекайся, поки кіт почне слухати.',
     'Puedes pulsar el botón para empezar a hablar.'),
])
@pytest.mark.parametrize('separator', ['\n\n', ' '])
def test_correct_intro_cannot_hide_foreign_continuation(target, good, bad, separator):
    assert not reply_language_allowed((good + ' ') * 4 + separator + bad, target)


def test_quoted_english_is_not_a_spanish_command_exception():
    assert not reply_language_allowed('Скажи "Turn on the lights", щоб увімкнути світло.', 'uk')
    assert not reply_language_allowed('"Enciende las luces y abre la puerta del coche."', 'uk')


def test_selected_languages_do_not_accept_each_others_prose():
    assert not reply_language_allowed('Hola', 'uk')
    assert not reply_language_allowed('Respuesta', 'uk')
    assert not reply_language_allowed('Привіт, я допоможу налаштувати твій автомобіль.', 'es')
    assert not reply_language_allowed('Hola, puedo ayudarte a configurar tu coche.', 'uk')


def test_unknown_target_fails_closed():
    assert not reply_language_allowed('Hola', 'auto')
    assert not reply_language_allowed('Hello', 'en')
    assert not reply_language_allowed(None, 'es')


def test_long_unpunctuated_prose_retains_context_in_last_window():
    text = ('Puedes abrir la configuración del coche y revisar el micrófono ' * 5) + 'configuración'
    assert len(text.split()) > 50
    assert reply_language_allowed(text, 'es')


def test_shared_detector_is_safe_for_request_threads():
    examples = [('Hola, puedo ayudarte con el coche.', 'es'),
                ('Привіт! Я допоможу з налаштуваннями.', 'uk'),
                ('Please click the microphone button.', 'es')] * 3
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda pair: reply_language_allowed(*pair), examples))
    assert results == [True, True, False] * 3
