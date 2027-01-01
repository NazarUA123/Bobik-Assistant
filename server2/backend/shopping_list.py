"""Deterministic shopping-list intents. The phone owns and confirms every change."""
import re
import unicodedata

from .assistant_actions import _answer, _fold


LIST = r'(?:(?:la|mi|una) )?lista (?:de (?:la )?)?compras?'
PAGE = {'uno': 1, 'una': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5}


def _normalized(text):
    text = re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text)).strip(' ¿?¡!.,;:')
    folded = _fold(text)
    prefix = re.match(r'^(?:(?:oye )?bobik[, ]+)?(?:por favor[, ]+)?(?:(?:me )?(?:puedes|podrias) |quiero que |necesito que )?', folded)
    text = text[prefix.end():]
    suffix = re.search(r'[, ]+por favor$', _fold(text))
    if suffix:
        text = text[:suffix.start()]
    return text, _fold(text)


def _items(raw):
    pieces = [re.sub(r'\s+', ' ', p).strip(' .,:;') for p in re.split(r'\s*[,;]\s*|\s+y\s+', raw, flags=re.I)]
    pieces = [p for p in pieces if p]
    if not 1 <= len(pieces) <= 20 or any(len(p) > 120 or any(ord(c) < 32 for c in p) for p in pieces):
        return None
    return pieces


def interpret_shopping_command(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 1500:
        return None
    original, folded = _normalized(text)
    if re.match(r'^(?:no|nunca|jamas|evita)\b', folded):
        return None
    if re.fullmatch(r'(?:(?:abre|abrir|muestra|muestrame|ensena|ensename|lee|leer|dime|ver|consulta|entra en|entra a|ve a|vuelve a|ir a) )?' + LIST + r'|que (?:tengo|hay) en ' + LIST + r'|que (?:tengo que|me falta) comprar', folded):
        return _answer('El móvil mostrará y leerá tu lista de la compra.', {'type': 'shopping_list'})
    paged = re.fullmatch(r'(?:(?:lee|muestra|abre) (?:la )?)?pagina (\d{1,2}|uno|una|dos|tres|cuatro|cinco) de ' + LIST + r'|' + LIST + r' pagina (\d{1,2}|uno|una|dos|tres|cuatro|cinco)', folded)
    if paged:
        raw = paged[1] or paged[2]
        return _answer('El móvil leerá esa página de la lista.', {'type': 'shopping_list', 'page': PAGE.get(raw, int(raw) if raw.isdigit() else 1)})
    if re.fullmatch(r'(?:vacia|vaciar|borra|borrar|elimina|eliminar|limpia|limpiar) ' + LIST + r'(?: completa| entera)?', folded):
        return _answer('El móvil intentará vaciar la lista de la compra.', {'type': 'shopping_clear'})

    verbs = [
        ('shopping_add', r'anade|anadir|agrega|agregar|apunta|apuntar|pon|poner|mete|meter|incluye|incluir', r'(?:a|en)'),
        ('shopping_remove', r'quita|quitar|borra|borrar|elimina|eliminar|saca|sacar', r'de'),
    ]
    for kind, verb, preposition in verbs:
        match = re.fullmatch(r'(?:' + verb + r') (.+?) ' + preposition + r' ' + LIST, folded)
        if match:
            items = _items(original[match.start(1):match.end(1)])
        else:
            match = re.fullmatch(r'(?:' + verb + r') ' + preposition + r' ' + LIST + r' (.+)', folded)
            if not match:
                continue
            items = _items(original[match.start(1):match.end(1)])
        if not items:
            return _answer('Dime entre uno y veinte productos breves, por ejemplo: añade leche y pan a la lista de la compra.')
        return _answer('El móvil comprobará el cambio en tu lista de la compra.', {'type': kind, 'items': items})

    checked = re.fullmatch(r'(?:marca|marcar|tacha|tachar) (.+?) (?:como )?(comprad[oa]s?|pendientes?)(?: (?:en|de) ' + LIST + r')?', folded)
    unchecked = re.fullmatch(r'(?:desmarca|desmarcar) (.+?)(?: (?:en|de) ' + LIST + r')?', folded)
    if checked or unchecked:
        match = checked or unchecked
        items = _items(original[match.start(1):match.end(1)])
        if not items:
            return _answer('Dime qué producto de la lista quieres marcar, por ejemplo: marca leche como comprada.')
        completed = bool(checked and checked[2].startswith('comprad'))
        return _answer('El móvil comprobará los productos de tu lista.', {'type': 'shopping_check', 'items': items, 'completed': completed})
    return None
