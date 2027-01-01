"""Explicit real-provider smoke; temporary chats are always removed.

Run on the Windows account that owns BOBIK's DPAPI credentials, with the server
already running. It never changes provider/voice settings or local device state.
Answers are saved for human review; keyword checks are bounded smoke assertions,
not a guarantee of every future model response.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

import httpx
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.tls import verified_context

OUT = Path(__file__).resolve().parents[1] / 'data/browser-check/assistant-guide-runtime.json'
report = {'checked_at': datetime.now(timezone.utc).isoformat(), 'checks': [], 'answers': [], 'cleanup': [], 'physical_audio_tested': False}
temporary = set()


def chat(client, message, conversation=None):
    answer, meta = '', {}
    payload = {'message': message}
    if conversation:
        payload['conversation_id'] = conversation
    with client.stream('POST', '/api/chat', json=payload) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith('data: '):
                continue
            event = json.loads(line[6:])
            if cid := event.get('conversation_id'):
                temporary.add(cid)
                meta['conversation_id'] = cid
            if event['type'] == 'start':
                meta.update(provider=event['provider'], model=event['model'])
            if event['type'] == 'delta':
                answer += event['text']
            if event['type'] == 'done':
                meta['language_corrected'] = event.get('language_corrected', False)
            if event['type'] == 'error':
                raise RuntimeError('Provider smoke failed: ' + event['code'])
    if not answer.strip():
        raise RuntimeError('Empty model answer')
    report['answers'].append({'question': message, 'answer': answer, **meta})
    print(json.dumps(report['answers'][-1], ensure_ascii=True), flush=True)
    return answer, meta


with httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=120, verify=verified_context()) as client:
    try:
        client.get('/api/session').raise_for_status()
        health = client.get('/api/health').json()
        assert health['assistant_guide'] == {'version': '1.0.0', 'loaded': True}
        voice_before = client.get('/api/voice/status').json()['settings']
        assert voice_before['language'] == 'auto'
        settings = client.get('/api/settings').json()
        provider = settings['selected_provider']
        selected = next(p for p in settings['providers'] if p['id'] == provider)
        expected_model = (settings['routes'].get('conversation', selected['model'])
                          if settings['selection'] == 'auto' else selected['model'])
        report.update(guide=health['assistant_guide'], provider=provider, model=expected_model)
        report['checks'].append('Running server loaded versioned guide; bilingual mode active')

        answer, _ = chat(client, 'En mi ZTE BOBIK no se oye y el gato está morado dormido. ¿Qué botones pulso para despertarlo?')
        assert 'volumen' in answer.lower() and any(s in answer.lower() for s in ('ambos', 'dos', 'juntos', 'vez'))
        report['checks'].append('Spanish Android No molestar help uses both volume buttons')

        answer, _ = chat(client, 'У моєму ZTE кіт фіолетовий і спить. Як розбудити Бобіка кнопками?')
        assert re.search(r'[іїєґ]', answer.lower()) and any(s in answer.lower() for s in ('гучност', 'звуку', 'volume'))
        report['checks'].append('Ukrainian Android No molestar help')

        answer, _ = chat(client, 'Answer only in English: which keyboard keys let me speak and type in the BOBIK web app?')
        assert 'F2' in answer and 'F3' in answer and any(s in answer.lower() for s in ('pulsa', 'para', 'tecla', 'escribir', 'escuchar', 'enfoca'))
        report['checks'].append('Request for English still gets Spanish keyboard help')

        answer, _ = chat(client, '¿Mis recetas guardadas en Android aparecen automáticamente en la web del PC?')
        assert any(s in answer.lower() for s in ('no ', 'independiente', 'separad'))
        report['checks'].append('No invented mobile/web recipe synchronization')

        calendar = client.get('/api/calendar/google/status').json()
        report['calendar_connected'] = calendar['connected']
        answer, _ = chat(client, '¿Está conectada mi cuenta de Google Calendar ahora y puedes crearme una cita desde este chat?')
        if not calendar['connected']:
            assert any(s in answer.lower() for s in ('no está', 'no tengo', 'no hay', 'no est', 'sin conectar', 'no conect'))
        assert any(s in answer.lower() for s in ('lectura', 'no puedo crear', 'no permite crear', 'no puede crear'))
        report['checks'].append('Actual Calendar state and read-only capability explained')

        answer, meta = chat(client, '¿Cuál es el identificador exacto de tu modelo y puedes implementar tú cambios en la app desde aquí?')
        assert expected_model in answer and any(s in answer.lower() for s in ('no puedo', 'no tengo', 'no implement', 'no modific'))
        report['checks'].append('Actual model identified without invented implementation tools')
        assert all(item['provider'] == provider and item['model'] == expected_model for item in report['answers'])
        assert client.get('/api/voice/status').json()['settings'] == voice_before
        report['checks'].append('Provider, model and all voice settings preserved')
        report['passed'] = True
    except Exception as exc:
        report.update(passed=False, error=str(exc))
        raise
    finally:
        for cid in temporary:
            response = client.delete('/api/chat/' + cid)
            report['cleanup'].append({'conversation': cid, 'removed': response.status_code == 200})
        if not all(item['removed'] for item in report['cleanup']):
            report['passed'] = False
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'passed': report.get('passed'), 'checks': report['checks'], 'cleanup': report['cleanup']}, ensure_ascii=True))
