"""Explicit end-to-end LAN/API check; removes only the records it creates."""
import io
import json
from pathlib import Path
import ssl
import time
from uuid import uuid4
import wave

import httpx

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://192.168.0.42:9443'
report = {'url': URL, 'checks': [], 'physical_voice_test': False, 'different_pc_test': False}
tls = ssl.create_default_context(cafile=str(ROOT / 'data/mobile-tls/server.pem'))
headers = {'origin': URL}
created = []


with httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=15) as local, httpx.Client(base_url=URL, verify=tls, trust_env=False, timeout=90, headers=headers) as client:
    try:
        local.get('/api/session').raise_for_status()
        code = local.post('/api/web/pairing', json={}).json()['code']
        client.post('/api/web/pair', json={'code': code}).raise_for_status()
        report['checks'].append('TLS certificate and IP verified using public certificate, paired cookie')

        def action(payload):
            response = client.post('/api/web/action', json=payload)
            response.raise_for_status()
            return response.json()

        name = 'Verificación temporal ' + str(uuid4())[:8]
        added = action({'type': 'shopping_add', 'items': [name]})
        created.append({'type': 'shopping_remove', 'items': [name]})
        assert any(x['name'] == name for x in added['state']['shopping'])
        action({'type': 'shopping_check', 'items': [name], 'completed': True})
        persisted = client.get('/api/web/state').json()
        assert next(x for x in persisted['shopping'] if x['name'] == name)['completed']
        report['checks'].append('Shopping add/check persisted on server; test item removed in cleanup')

        command = client.post('/api/assistant/command', json={'text': 'pon un temporizador de una hora'}).json()
        assert command['action']['type'] == 'schedule'
        result = action(command['action'])
        agenda_id = result['state']['agenda'][-1]['id']
        created.append({'type': 'schedule_delete', 'id': agenda_id})
        action({'type': 'schedule_dismiss', 'id': agenda_id})
        report['checks'].append('Timer interpreted, saved and dismissed; test event removed in cleanup')

        response = client.post('/api/assistant/command', json={'text': 'crea una receta sencilla de tortilla francesa con tomate para dos personas'})
        response.raise_for_status(); recipe = response.json()
        assert recipe.get('action', {}).get('type') == 'recipe', recipe.get('reply')
        result = action(recipe['action'])
        saved = result['state']['recipes'][0]
        created.append({'type': 'recipe_delete', 'id': saved['id']})
        assert saved['title'] and len(saved['ingredients']) >= 2 and len(saved['steps']) >= 1
        report['checks'].append('Real configured provider generated valid recipe; server saved ingredients and steps; test recipe removed')

        search = client.post('/api/assistant/command', json={'text': 'busca en internet Ayuntamiento de Móstoles'}).json()
        assert search.get('action', {}).get('results'), search.get('reply')
        assert all(x['url'].startswith(('https://', 'http://')) for x in search['action']['results'])
        report['checks'].append('Real internet search returned attributed HTTP sources')

        audio = client.post('/api/audio/tts', json={'text': 'Pon un temporizador de cinco minutos.'})
        audio.raise_for_status()
        with wave.open(io.BytesIO(audio.content)) as wav:
            report['tts'] = {'sample_rate': wav.getframerate(), 'seconds': round(wav.getnframes() / wav.getframerate(), 2)}
        response = client.post('/api/audio/stt', content=audio.content, headers={'content-type': 'audio/wav'})
        response.raise_for_status(); text = response.json()['text']
        assert 'temporizador' in text.lower(), text
        report['checks'].append('Real Piper speech transcribed by real Whisper on server (synthetic speech, not physical microphone)')
        report['passed'] = True
    except Exception as exc:
        report['passed'] = False
        report['error'] = str(exc)
        raise
    finally:
        failures = []
        for payload in reversed(created):
            try:
                client.post('/api/web/action', json=payload).raise_for_status()
            except Exception:
                failures.append(payload['type'])
        report['cleanup_failures'] = failures
        try:
            client.post('/api/web/logout', json={}).raise_for_status()
        except Exception:
            pass
        path = ROOT / 'data/browser-check/lan-runtime-report.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        print(json.dumps(report, indent=2, ensure_ascii=True))
