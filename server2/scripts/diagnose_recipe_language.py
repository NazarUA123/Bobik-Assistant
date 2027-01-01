"""One read-only recipe generation through the configured application provider.

Writes only generated text and local validation diagnostics, never credentials,
conversations, settings, or saved recipes.
"""
import asyncio
import copy
import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.main import create_app
from backend import recipes, reply_language

ROOT = Path(__file__).resolve().parents[1]
attempts = []


class ObservedProvider:
    def __init__(self, provider):
        self.provider = provider
        self.config = provider.config

    async def stream(self, messages, model):
        provider = copy.copy(self.provider)
        provider.config = self.config
        attempt = {'number': len(attempts) + 1, 'model': model, 'raw': ''}
        attempts.append(attempt)
        started = time.monotonic()
        try:
            async for part in provider.stream(messages, model):
                attempt['raw'] += part
                yield part
        except Exception as exc:
            attempt['generation_error'] = type(exc).__name__
            raise
        finally:
            attempt['seconds'] = round(time.monotonic() - started, 3)


async def main():
    app = create_app()
    def choose(task):
        provider, model = app.state.conversations.choose(task)
        return ObservedProvider(provider), model
    result = await recipes.interpret_recipe_command(
        'Створи рецепт рису з овочами для двох', choose=choose, language='auto')
    for attempt in attempts:
        try:
            recipe = recipes.validate_recipe(attempt['raw'])
            attempt['structure_valid'] = True
            prose = '. '.join([recipe['title'], *recipe['ingredients'], *recipe['steps']])
            attempt['language_allowed'] = reply_language.reply_language_allowed(prose, 'uk')
            attempt['whole_language'] = reply_language._rank(prose)[0][0]
            attempt['ambiguous_segments'] = [
                {'text': segment, 'top_languages': reply_language._rank(segment)[:3],
                 'uk_score': dict(reply_language._rank(segment))['uk']}
                for segment in re.split(r'(?:\r?\n)+|(?<=[.!?;])\s+', prose)
                if segment.strip() and not reply_language._segment_allowed(segment, 'uk')]
        except (ValueError, TypeError, KeyError) as exc:
            attempt['structure_valid'] = False
            attempt['structure_error'] = str(exc)
    report = {'attempts': attempts, 'result': result,
              'recipes_saved': False, 'settings_changed': False}
    out = ROOT / 'data/browser-check' / (sys.argv[1] if len(sys.argv) > 1 else 'recipe-language-attempts.json')
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True, indent=2))
    await app.state.google_calendar.close()


asyncio.run(main())
