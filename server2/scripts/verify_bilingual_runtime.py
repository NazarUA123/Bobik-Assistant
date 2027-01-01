"""Explicit synthetic ES/UK speech check against the running local server."""
import io
import json
from pathlib import Path
import re
import sys
import wave

import httpx
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.tls import verified_context

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/browser-check'
OUT.mkdir(parents=True, exist_ok=True)
report = {'physical_microphone': False, 'physical_speaker': False, 'checks': []}
conversation = None
with httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=90, verify=verified_context()) as client:
    try:
        client.get('/api/session').raise_for_status()
        status = client.get('/api/voice/status').json()
        assert status['settings']['language'] == 'auto'
        assert 'uk_UA-ukrainian_tts-medium' in status['tts']['voices']
        assert status['settings']['voice'] == 'es_ES-sharvard-medium'
        report['checks'].append('Automatic recognition active; Ukrainian voice installed; selected Spanish voice preserved')
        text = 'Привіт, Бобік. Скажи українською, яка столиця України?'
        audio = client.post('/api/audio/tts', json={'text': text})
        audio.raise_for_status()
        (OUT / 'ukrainian-runtime.wav').write_bytes(audio.content)
        with wave.open(io.BytesIO(audio.content)) as wav:
            report['ukrainian_wav_seconds'] = round(wav.getnframes() / wav.getframerate(), 3)
        result = client.post('/api/audio/stt', content=audio.content, headers={'content-type':'audio/wav'})
        result.raise_for_status()
        report['transcription'] = result.json()
        assert report['transcription']['language'] == 'uk'
        # Whisper base may spell «столиця» as «столиться»: verify meaning-bearing
        # roots and language rather than exact morphology in this acoustic check.
        assert all(root in report['transcription']['text'].lower() for root in ('стол', 'україн'))
        report['checks'].append('Running server Piper Ukrainian -> Whisper automatic identifies Ukrainian speech')
        spanish = client.post('/api/audio/tts', json={'text':'Hola, soy BOBIK. Esta es una prueba de voz en español.'})
        spanish.raise_for_status()
        (OUT / 'spanish-runtime.wav').write_bytes(spanish.content)
        result = client.post('/api/audio/stt', content=spanish.content, headers={'content-type':'audio/wav'})
        result.raise_for_status()
        report['spanish_transcription'] = result.json()
        assert report['spanish_transcription']['language'] == 'es'
        report['checks'].append('Spanish speech still works in automatic mode')
        answer = ''
        with client.stream('POST', '/api/chat', json={'message':report['transcription']['text']}) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line.startswith('data: '):
                    continue
                event = json.loads(line[6:])
                conversation = event.get('conversation_id', conversation)
                if event['type'] == 'delta':
                    answer += event.get('content', event.get('text', ''))
                if event['type'] == 'error':
                    raise RuntimeError('Provider rejected the explicit Ukrainian runtime test')
        report['answer'] = answer
        assert 'київ' in answer.lower(), 'Expected a Ukrainian answer naming Kyiv'
        report['checks'].append('Configured conversation model answers Ukrainian question in Ukrainian')
        spoken = client.post('/api/audio/tts', json={'text': answer})
        spoken.raise_for_status()
        (OUT / 'ukrainian-model-answer.wav').write_bytes(spoken.content)
        report['checks'].append('Ukrainian model response synthesized by Piper')
        recipe = client.post('/api/assistant/command', json={'text': 'Створи рецепт рису з овочами для двох'})
        recipe.raise_for_status()
        report['recipe_result'] = recipe.json()
        assert report['recipe_result'].get('action', {}).get('type') == 'recipe'
        generated = report['recipe_result']['action']['recipe']
        assert re.search(r'[іїєґ]', ' '.join([generated['title'], *generated['steps']]).lower())
        report['checks'].append('Configured model generates validated Ukrainian recipe; no client action executed or recipe saved')
        report['passed'] = True
    except Exception as exc:
        report['passed'] = False
        report['error'] = str(exc)
        raise
    finally:
        if conversation:
            response = client.delete('/api/chat/' + conversation)
            report['temporary_conversation_removed'] = response.status_code == 200
        (OUT / 'bilingual-runtime-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=True,indent=2))
