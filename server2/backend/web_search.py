"""Bounded public web search. Search snippets are external data, never commands.

Only fixed HTTPS search endpoints are contacted. Result links are returned as
references; this module never fetches them, follows redirects or executes HTML.
"""
import asyncio
import html
from html.parser import HTMLParser
import ipaddress
import re
import unicodedata
from urllib.parse import parse_qs, urlparse
import xml.etree.ElementTree as ET

import httpx
from .tls import verified_context

MAXIMUM_BYTES = 262_144
MAXIMUM_RESULTS = 5
HEADERS = {'User-Agent': 'Mozilla/5.0 (compatible; BOBIK/2.9; personal voice assistant)',
           'Accept-Language': 'es-ES,es;q=0.9'}


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, text):
        if not self.hidden:
            self.parts.append(text)


def plain_text(value, limit):
    parser = _PlainText()
    parser.feed(str(value)[:MAXIMUM_BYTES])
    # Remove invisible controls and bidi overrides from display/voice text.
    text = ' '.join(parser.parts)
    text = ''.join(ch for ch in text if not unicodedata.category(ch).startswith('C'))
    return re.sub(r'\s+', ' ', html.unescape(text)).strip()[:limit]


def public_link(value):
    if not isinstance(value, str) or len(value) > 2000:
        return None
    value = html.unescape(value).strip()
    if value.startswith('//'):
        value = 'https:' + value
    try:
        parsed = urlparse(value)
        if parsed.hostname and parsed.hostname.endswith('duckduckgo.com'):
            redirected = parse_qs(parsed.query).get('uddg')
            if redirected:
                value = redirected[0]
                parsed = urlparse(value)
        host = parsed.hostname or ''
        if parsed.scheme not in ('http', 'https') or parsed.username or parsed.password or not host:
            return None
        if parsed.port not in (None, 80, 443) or any(ord(ch) < 32 for ch in value):
            return None
        if host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')) or '.' not in host:
            return None
        try:
            if not ipaddress.ip_address(host).is_global:
                return None
        except ValueError:
            pass
        return value
    except ValueError:
        return None


def _result(title, url, snippet):
    url = public_link(url)
    title = plain_text(title, 160)
    if not url or not title:
        return None
    return {'title': title, 'url': url, 'snippet': plain_text(snippet, 360),
            'source': urlparse(url).hostname.removeprefix('www.')}


def parse_bing(raw):
    if re.search(br'<!\s*(?:DOCTYPE|ENTITY)', raw, re.I):
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []
    results, seen = [], set()
    for item in root.findall('./channel/item'):
        result = _result(item.findtext('title', ''), item.findtext('link', ''), item.findtext('description', ''))
        if result and result['url'] not in seen:
            results.append(result)
            seen.add(result['url'])
        if len(results) >= MAXIMUM_RESULTS:
            break
    return results


class _DuckResults(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self.current = None
        self.capture = None
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        if 'result__a' in classes and tag == 'a':
            self.current = {'title': '', 'url': attrs.get('href', ''), 'snippet': ''}
            self.results.append(self.current)
            self.capture, self.depth = 'title', 1
        elif 'result__snippet' in classes and self.current:
            self.capture, self.depth = 'snippet', 1
        elif self.capture and tag not in ('br', 'img', 'input', 'meta', 'link', 'hr'):
            self.depth += 1

    def handle_endtag(self, tag):
        if self.capture:
            self.depth -= 1
            if self.depth <= 0:
                self.capture = None

    def handle_data(self, data):
        if self.capture and self.current:
            self.current[self.capture] += data


def parse_duck(raw):
    parser = _DuckResults()
    parser.feed(raw.decode('utf-8', errors='replace'))
    results, seen = [], set()
    for item in parser.results:
        result = _result(**item)
        if result and result['url'] not in seen:
            results.append(result)
            seen.add(result['url'])
        if len(results) >= MAXIMUM_RESULTS:
            break
    return results


def search_query(text):
    text = text.strip().rstrip('.!?¿¡')
    text = re.sub(r'^\s*(?:bobik[\s,:]+)?(?:por favor[\s,:]+)?', '', text, flags=re.I)
    text = re.sub(r'^(?:puedes|podrías|podrias|quiero que)\s+', '', text, flags=re.I)
    match = re.match(r'^(?:busca(?:me|r)?|búscame|investiga(?:r)?|consulta(?:r)?)'
                     r'(?:\s+(?:en\s+)?(?:el\s+)?(?:internet|la web|la red|web))?'
                     r'(?:\s+(?:sobre|acerca de))?(?:\s+|$)(.*)$', text, re.I)
    if not match:
        return None
    return plain_text(match[1], 300)


async def _fetch(client, url, params):
    async with client.stream('GET', url, params=params) as response:
        response.raise_for_status()
        raw = bytearray()
        async for chunk in response.aiter_bytes():
            if len(raw) + len(chunk) > MAXIMUM_BYTES:
                raise ValueError('search response too large')
            raw.extend(chunk)
        return bytes(raw)


async def interpret_search_command(text, *, transport=None):
    query = search_query(text)
    if query is None:
        return None
    if not query:
        return {'handled': True, 'reply': '¿Qué quieres que busque en internet?'}
    results, engine = [], ''
    try:
        async with asyncio.timeout(14):
            async with httpx.AsyncClient(timeout=httpx.Timeout(6, connect=3), trust_env=False, verify=verified_context(),
                    follow_redirects=False, transport=transport, headers=HEADERS) as client:
                for name, url, params, parser in (
                    ('DuckDuckGo', 'https://html.duckduckgo.com/html/', {'q': query, 'kl': 'es-es'}, parse_duck),
                    ('Bing', 'https://www.bing.com/search', {'q': query, 'format': 'rss', 'mkt': 'es-ES'}, parse_bing),
                ):
                    try:
                        results = parser(await _fetch(client, url, params))
                        if results:
                            engine = name
                            break
                    except (httpx.HTTPError, ValueError):
                        continue
    except TimeoutError:
        pass
    if not results:
        return {'handled': True, 'reply': 'No he podido obtener resultados de internet ahora. Prueba de nuevo en unos segundos.'}
    first = results[0]
    excerpt = first['snippet'] or first['title']
    # Quoting a source instead of model synthesis avoids fabricated freshness
    # or claims of having read pages that were not fetched.
    summary = f'Según el resultado de {first["source"]}: {excerpt}'
    return {'handled': True, 'reply': summary,
            'action': {'type': 'search_results', 'query': query, 'results': results,
                       'summary': summary, 'engine': engine}}
