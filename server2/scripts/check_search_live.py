import asyncio
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from backend.web_search import _fetch, HEADERS, parse_bing, parse_duck, search_query

async def main():
    query = search_query('Busca en internet NASA Marte planeta rojo')
    print('Query:', query)
    async with httpx.AsyncClient(timeout=8, trust_env=False, headers=HEADERS) as c:
        for engine, url, params, parse in [
            ('bing', 'https://www.bing.com/search', {'q': query, 'format': 'rss', 'setlang': 'es-ES', 'cc': 'es'}, parse_bing),
            ('duck', 'https://html.duckduckgo.com/html/', {'q': query, 'kl': 'es-es'}, parse_duck),
            ('bing_quoted', 'https://www.bing.com/search', {'q': 'NASA "Marte" "planeta rojo"', 'format': 'rss', 'mkt': 'es-ES'}, parse_bing),
        ]:
            try:
                raw = await _fetch(c, url, params)
                results = parse(raw)
                print(json.dumps({'engine': engine, 'length': len(raw), 'results': results}, ensure_ascii=True))
            except Exception as e:
                print(engine, type(e).__name__)

asyncio.run(main())
