"""Small live integration check; remove only the conversation created here."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx


root = Path(__file__).resolve().parents[2]
report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'checks': {}}
cid = None
with httpx.Client(base_url='http://127.0.0.1:8000', timeout=95, trust_env=False) as client:
    for attempt in range(20):
        try:
            client.get('/api/health').raise_for_status()
            break
        except httpx.HTTPError:
            time.sleep(1)
    client.get('/api/session').raise_for_status()

    def command(text, **extra):
        response = client.post('/api/assistant/command', json={'text': text, **extra})
        response.raise_for_status()
        return response.json()

    for text, kind in [('sal del menú', 'navigate'), ('mis recetas', 'recipes'), ('siguiente paso', 'recipe_step'), ('ayuda', 'help')]:
        assert command(text)['action']['type'] == kind
    report['checks']['navigation_commands'] = True
    result = command('Busca en internet NASA Marte planeta rojo')
    assert result.get('action', {}).get('type') == 'search_results', result.get('reply')
    results = result['action']['results']
    assert any('marte' in (r['title'] + ' ' + r['snippet']).lower() or 'mars' in (r['title'] + ' ' + r['snippet']).lower() for r in results), results
    report['checks']['web_search'] = {'engine': result['action']['engine'], 'sources': [r['source'] for r in results]}
    print('Búsqueda real con fuentes: OK', flush=True)

    recipe = command('Crea una receta sencilla de arroz con verduras para dos personas')
    assert recipe.get('action', {}).get('type') == 'recipe', recipe.get('reply')
    data = recipe['action']['recipe']
    assert len(data['ingredients']) >= 2 and len(data['steps']) >= 1
    report['checks']['recipe_generation'] = {'title': data['title'], 'steps': len(data['steps']), 'ingredients': len(data['ingredients'])}
    print('Receta real generada y validada: OK', flush=True)
    try:
        saved = client.post('/api/assistant/context', json={'text': 'Para esta prueba recuerda que mi perro se llama Canelo.', 'reply': 'Tu perro se llama Canelo.'})
        saved.raise_for_status()
        cid = saved.json()['conversation_id']
        response = client.post('/api/chat', json={'message': '¿Cómo se llama mi perro? Responde solo su nombre.', 'conversation_id': cid})
        response.raise_for_status()
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
        answer = ''.join(e.get('text', '') for e in events if e['type'] == 'delta')
        assert any(e['type'] == 'done' for e in events) and 'canelo' in answer.lower(), answer
        report['checks']['conversation_memory_live'] = True
        print('Continuidad de conversación con NIM: OK', flush=True)
    finally:
        if cid:
            client.delete('/api/chat/' + cid).raise_for_status()
out = root / 'android/build/ui-validation/assistant-v29-api.json'
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('Informe: ' + str(out), flush=True)
