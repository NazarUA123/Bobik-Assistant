"""Explicit, bounded NVIDIA NIM benchmark using only generic Spanish prompts.

No settings are changed. The NVIDIA credential is read through Windows DPAPI
only after --run is supplied; it is never accepted as a command-line argument,
printed, or written. Real inference can consume the account's quota or credit.
"""
import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.security import DPAPIStore

ENDPOINT = 'https://integrate.api.nvidia.com/v1/chat/completions'
DEFAULT_MODELS = (
    'nvidia/nemotron-3.5-lightning-30b-a3b',
    'google/gemma-3-4b-it',
    'google/gemma-3-12b-it',
    'nvidia/nemotron-3.5-bolt-e4b',
)
PROMPTS = (
    'Saluda a una persona que vuelve a casa y ofrece ayuda. Usa dos frases breves en español.',
    'Tengo dos manzanas y compro tres más. ¿Cuántas tengo? Responde en español con una frase breve.',
    'Dime en español una manera sencilla de recordar beber agua. Solo una frase breve.',
)
SAFE_RATE_HEADERS = (
    'x-ratelimit-limit-requests', 'x-ratelimit-remaining-requests',
    'x-ratelimit-limit-tokens', 'x-ratelimit-remaining-tokens',
    'retry-after',
)


async def measure(client, model, prompt, *, timeout=30):
    """TTFT means first visible content, excluding role and reasoning events."""
    start = time.perf_counter()
    first = None
    chunks = []
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.3, 'max_tokens': 128, 'stream': True}
    # The official NIM model cards document this switch. Without it these
    # models can spend the whole short token budget on hidden reasoning.
    if model in ('nvidia/nemotron-3.5-lightning-30b-a3b', 'nvidia/nemotron-3.5-bolt-e4b'):
        body['chat_template_kwargs'] = {'enable_thinking': False}
    result = {'model': model, 'status': 'interrupted', 'max_tokens': 128,
              'chat_template_kwargs': body.get('chat_template_kwargs')}
    try:
        async with asyncio.timeout(timeout):
            async with client.stream('POST', ENDPOINT, json=body) as response:
                result['http_status'] = response.status_code
                result['quota_headers'] = {
                    name: response.headers[name][:100]
                    for name in SAFE_RATE_HEADERS if name in response.headers
                }
                if response.status_code != 200:
                    result['status'] = {
                        401: 'credential_rejected', 403: 'access_denied',
                        404: 'model_unavailable', 429: 'quota_or_rate_limit',
                    }.get(response.status_code, 'provider_error')
                else:
                    async for line in response.aiter_lines():
                        if not line.startswith('data:'):
                            continue
                        payload = line[5:].strip()
                        if payload == '[DONE]':
                            result['status'] = 'ok' if chunks else 'no_visible_content'
                            break
                        event = json.loads(payload)
                        if event.get('error'):
                            result['status'] = 'provider_error'
                            break
                        usage = event.get('usage')
                        if isinstance(usage, dict):
                            result['usage'] = {
                                key: usage[key] for key in
                                ('prompt_tokens', 'completion_tokens', 'total_tokens')
                                if isinstance(usage.get(key), int)
                            }
                        for choice in event.get('choices', []):
                            content = (choice.get('delta') or {}).get('content')
                            if isinstance(content, str) and content:
                                if first is None:
                                    first = time.perf_counter()
                                chunks.append(content)
                            if choice.get('finish_reason'):
                                result['finish_reason'] = choice['finish_reason']
                                result['status'] = 'ok' if chunks else 'no_visible_content'
    except (TimeoutError, httpx.TimeoutException):
        result['status'] = 'timeout'
    except httpx.HTTPError:
        result['status'] = 'network_error'
    except (ValueError, TypeError, KeyError):
        result['status'] = 'invalid_stream'
    result['ttft_seconds'] = round(first - start, 4) if first is not None else None
    result['total_seconds'] = round(time.perf_counter() - start, 4)
    # Both input and output concern only the fixed, generic prompts above.
    result['response'] = ''.join(chunks)[:2000]
    return result


def summarize(rows):
    summary = []
    for model in dict.fromkeys(row['model'] for row in rows):
        model_rows = [row for row in rows if row['model'] == model]
        good = [row for row in model_rows if row['status'] == 'ok' and row['ttft_seconds'] is not None]
        summary.append({
            'model': model, 'successful_runs': len(good), 'runs': len(model_rows),
            'median_ttft_seconds': round(statistics.median(row['ttft_seconds'] for row in good), 4) if good else None,
            'median_total_seconds': round(statistics.median(row['total_seconds'] for row in good), 4) if good else None,
        })
    return summary


async def run(args, key):
    rows = []
    # A single session reuses TLS connections, as a persistent assistant should.
    async with httpx.AsyncClient(
        headers={'Authorization': 'Bearer ' + key},
        timeout=httpx.Timeout(args.timeout, connect=min(10, args.timeout)),
        follow_redirects=False, trust_env=False,
    ) as client:
        for index in range(args.rounds):
            # Rotate order so the same model does not always receive the first call.
            ordered = args.model[index:] + args.model[:index]
            for model in ordered:
                row = await measure(client, model, PROMPTS[index], timeout=args.timeout)
                row['round'] = index + 1
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
                if row.get('http_status') in (401, 403, 429):
                    print(json.dumps({'status': 'stopped_after_access_or_quota_error'}), flush=True)
                    print(json.dumps({'summary': summarize(rows)}, ensure_ascii=False), flush=True)
                    return 1
    print(json.dumps({'summary': summarize(rows), 'billing': 'Not returned by inference API; consult NVIDIA account.'}, ensure_ascii=False), flush=True)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Authorize real inference, which can consume quota or credit.')
    parser.add_argument('--model', action='append', help='Candidate ID; repeat up to four times.')
    parser.add_argument('--rounds', type=int, choices=(2, 3), default=2)
    parser.add_argument('--timeout', type=float, default=30)
    args = parser.parse_args(argv)
    args.model = list(dict.fromkeys(args.model or DEFAULT_MODELS))
    if not 1 <= len(args.model) <= 4:
        parser.error('Choose between one and four models.')
    if not 3 <= args.timeout <= 60:
        parser.error('Timeout must be between 3 and 60 seconds.')
    if any(not model or len(model) > 180 or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./:@-' for c in model) for model in args.model):
        parser.error('Invalid model identifier.')
    if not args.run:
        print(json.dumps({'status': 'dry_run', 'models': args.model, 'rounds': args.rounds,
                          'requests': len(args.model) * args.rounds, 'max_tokens_per_request': 128,
                          'inference_executed': False, 'credential_read': False}))
        return 0
    try:
        secret_dir = ROOT / 'data' / 'secrets'
        if not (secret_dir / 'nvidia.dpapi').is_file():
            print(json.dumps({'status': 'credential_missing'}))
            return 1
        key = DPAPIStore(secret_dir).get('nvidia')
        if not key:
            print(json.dumps({'status': 'credential_missing'}))
            return 1
        return asyncio.run(run(args, key))
    except KeyboardInterrupt:
        print(json.dumps({'status': 'cancelled'}))
        return 130
    except Exception:
        # Exception messages can contain request details. Never print them here.
        print(json.dumps({'status': 'benchmark_unavailable_check_dpapi_or_dependencies'}))
        return 1


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
