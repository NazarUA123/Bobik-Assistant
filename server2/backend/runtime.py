"""Explicit resource profile; standard installations keep their existing paths."""
import os


def lite_enabled():
    return os.environ.get('BOBIK2_PROFILE', '').lower() == 'lite'


def lite_voice_defaults():
    # Official extra-low models. Spanish uses the Mexican accent deliberately:
    # the official catalogue has no low/extra-low voice for Spain.
    return {'tts_enabled': True, 'language': 'auto',
            'voice': 'es_MX-ald-x_low', 'ukrainian_voice': 'uk_UA-lada-x_low'}
