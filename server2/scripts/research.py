"""Read official sources; no provider secrets or model downloads."""
import concurrent.futures
import urllib.request

SOURCES = [
 'https://ai.google.dev/gemini-api/docs/pricing',
 'https://console.groq.com/docs/rate-limits',
 'https://raw.githubusercontent.com/SYSTRAN/faster-whisper/master/README.md',
 'https://raw.githubusercontent.com/OHF-Voice/piper1-gpl/main/README.md',
 'https://huggingface.co/rhasspy/piper-voices/raw/main/es/es_ES/davefx/medium/MODEL_CARD',
 'https://docs.api.nvidia.com/nim/docs',
 'https://ai.google.dev/gemini-api/docs/openai',
]
def fetch(url):
    try:
        text = urllib.request.urlopen(url, timeout=20).read().decode(errors='replace')
        lines = [l[:900] for l in text.splitlines() if any(k in l.lower() for k in ['free tier', 'per 1', 'flash-lite', 'int8', 'cuda 12', 'rate limit', 'license', 'pricing', 'quota'])]
        return url, text[:3000] if 'MODEL_CARD' in url else '\n'.join(lines)[:6500]
    except Exception as exc:
        return url, type(exc).__name__
if __name__ == '__main__':
    for url, result in concurrent.futures.ThreadPoolExecutor().map(fetch, SOURCES):
        print('SOURCE:', url, '\n', result, '\n')
