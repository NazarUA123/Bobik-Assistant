"""Exercise complete language-repair turns using realistic recipe output."""
import asyncio
import copy
import json

import pytest

from backend import recipes
from backend.reply_language import reply_language_allowed


ENGLISH_RECIPE = {
    'title': 'Rice with vegetables for two',
    'servings': 2,
    'ingredients': ['150 g rice', '1 carrot', '1 pepper', '100 g peas',
                    '1 onion', '2 cloves garlic', '2 tbsp oil', '500 ml water',
                    'Salt, pepper to taste'],
    'steps': ['Wash rice until water runs clear.',
              'Chop onion, carrot, pepper and garlic.',
              'Heat oil in a pan and sauté onion until transparent.',
              'Add carrot, pepper and garlic, fry 2 minutes.',
              'Add peas and rice, stir to coat with oil.',
              'Pour water, add salt and pepper, bring to boil.',
              'Cover, reduce heat and simmer 15-20 minutes until rice is cooked.',
              'Let stand covered 5 minutes before serving.'],
}

UKRAINIAN_RECIPE = {
    'title': 'Рис з овочами на двох',
    'servings': 2,
    'ingredients': ['150 г рису', '1 морква', '1 перець', '100 грамів горошку',
                    'Цибулина — 1 штука', '2 зубчики часнику', '2 столові ложки олії',
                    '500 мл води', 'Сіль і перець за смаком'],
    'steps': ['Промий рис до прозорої води.',
              'Наріж цибулю, моркву, перець і часник.',
              'Розігрій олію на сковороді та обсмаж цибулю до прозорості.',
              'Додай моркву, перець і часник та смаж 2 хвилини.',
              'Додай горошок і рис, перемішай з олією.',
              'Влий воду, додай сіль і перець та доведи до кипіння.',
              'Накрий кришкою, зменш вогонь і вари 15–20 хвилин до готовності рису.',
              'Залиш під кришкою на 5 хвилин перед подаванням.'],
}

# The local detector has too little evidence in these terse, valid Ukrainian
# ingredient values. Keep the conservative outcome explicit rather than
# changing detector thresholds or accepting a mixed-language recipe.
AMBIGUOUS_UKRAINIAN_RECIPE = copy.deepcopy(UKRAINIAN_RECIPE)
AMBIGUOUS_UKRAINIAN_RECIPE['ingredients'][3:5] = ['100 г горошку', '1 цибулина']


class RepairProvider:
    def __init__(self, outputs):
        self.config = {'max_tokens': 256, 'timeout': 120}
        self.outputs = list(outputs)
        self.calls = []
        self.closed = []

    async def stream(self, messages, model):
        call = len(self.calls)
        self.calls.append((copy.deepcopy(messages), model, self.config.copy()))
        try:
            output = self.outputs.pop(0)
            yield json.dumps(output, ensure_ascii=False)
        finally:
            self.closed.append(call)


def generate(provider):
    return asyncio.run(recipes.interpret_recipe_command(
        'Створи рецепт рису з овочами на двох',
        choose=lambda task: (provider, 'existing-model'), language='uk',
        history=[{'role': 'user', 'content': 'Попередній запит.'}],
    ))


def test_realistic_english_recipe_is_repaired_before_returning_mobile_action():
    provider = RepairProvider([ENGLISH_RECIPE, UKRAINIAN_RECIPE])
    result = generate(provider)
    assert result['action']['type'] == 'recipe'
    assert {key: result['action']['recipe'][key] for key in UKRAINIAN_RECIPE} == UKRAINIAN_RECIPE
    assert len(provider.calls) == 2
    repair_messages, model, _ = provider.calls[1]
    assert [message['role'] for message in repair_messages] == ['system', 'user']
    assert json.loads(repair_messages[1]['content']) == ENGLISH_RECIPE
    assert all(key in repair_messages[0]['content'] for key in ENGLISH_RECIPE)
    assert 'Ukrainian' in repair_messages[0]['content']
    assert 'Cyrillic' in repair_messages[0]['content']
    assert model == 'existing-model'
    assert provider.closed == [0, 1]
    assert provider.config == {'max_tokens': 256, 'timeout': 120}


@pytest.mark.parametrize('bad_step', [
    'Cook the rice for fifteen minutes.',
    'Варите рис пятнадцать минут.',
    'Cuece el arroz durante quince minutos.',
])
def test_repair_cannot_hide_foreign_step_in_otherwise_ukrainian_recipe(bad_step):
    mixed = copy.deepcopy(UKRAINIAN_RECIPE)
    mixed['steps'].append(bad_step)
    provider = RepairProvider([ENGLISH_RECIPE, mixed])
    result = generate(provider)
    assert 'action' not in result
    assert 'жодного рецепта не збережено' in result['reply']
    assert len(provider.calls) == 2


def test_clear_ukrainian_recipe_fragments_are_accepted_without_language_switches():
    prose = '. '.join([UKRAINIAN_RECIPE['title'],
                       *UKRAINIAN_RECIPE['ingredients'], *UKRAINIAN_RECIPE['steps']])
    assert reply_language_allowed(prose, 'uk')
    assert not reply_language_allowed(prose, 'es')


def test_ambiguous_ukrainian_fragments_remain_a_truthful_conservative_failure():
    provider = RepairProvider([ENGLISH_RECIPE, AMBIGUOUS_UKRAINIAN_RECIPE])
    result = generate(provider)
    assert 'action' not in result
    assert 'жодного рецепта не збережено' in result['reply']
    assert len(provider.calls) == 2
