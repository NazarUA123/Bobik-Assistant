"""Measure the existing local model on recorded sliding snapshots; never train.

Run with .venv/Scripts/python.exe scripts/wakeword/validate_phone_snapshots.py.
No microphone, audio download, provider, settings change, or model write is used.
The recording corpus includes training examples, so these checks establish a
preprocessing regression result, not independent field accuracy.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.phone_wake import PhoneWakeDetector

WINDOW = 51_200
STEP = 10_240
RATE = 16_000


def wav_bytes(samples):
    output = io.BytesIO()
    with wave.open(output, 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(samples.astype('<i2', copy=False).tobytes())
    return output.getvalue()


def read_samples(path):
    with wave.open(str(path), 'rb') as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, RATE):
            raise ValueError(f'Expected PCM16 mono 16000 Hz: {path.name}')
        return np.frombuffer(audio.readframes(audio.getnframes()), dtype='<i2')


def artifact_hashes(engine):
    paths = (engine._model_path(), engine.root / 'melspectrogram.onnx',
             engine.root / 'embedding_model.onnx')
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def measure(engine, stream, phase, timings):
    results = []
    for end in range(WINDOW + phase, len(stream) + 1, STEP):
        values = stream[end - WINDOW:end]
        candidate = engine._prepare_snapshot(values) is not None
        start = time.perf_counter()
        result = engine.detect(wav_bytes(values))
        elapsed = time.perf_counter() - start
        timings.append((elapsed, candidate))
        results.append({'end_seconds': end / RATE, 'score': result['score'],
                        'detected': result['detected'], 'candidate': candidate})
    return results


def summarize(results):
    return {'windows': len(results),
            'candidate_windows': sum(row['candidate'] for row in results),
            'detected_windows': sum(row['detected'] for row in results),
            'maximum_score': max((row['score'] for row in results), default=0.),
            'hit_end_seconds': [row['end_seconds'] for row in results if row['detected']]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data/wakeword/user')
    parser.add_argument('--models-dir', type=Path, default=ROOT / 'models')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    engine = PhoneWakeDetector(args.models_dir, lambda: {'sensitivity': .95})
    if not engine.status()['available']:
        parser.error('Local wake-word dependencies/model are unavailable.')
    before = artifact_hashes(engine)
    # Reuse the existing manifest for split and word timing annotations only.
    manifest_path = engine.root / 'REPORT_USER.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf8')) if manifest_path.is_file() else {}
    annotations = {Path(row['file']).name: row for row in manifest.get('recordings', [])}
    corpus = {label: [(path, read_samples(path)) for path in sorted((args.data_dir / label).glob('*.wav'))]
              for label in ('positive', 'negative')}
    if not all(corpus.values()):
        parser.error('Both positive and negative WAV recordings are required.')
    lead = np.zeros(3 * RATE, dtype=np.int16)
    tail = np.zeros(2 * RATE, dtype=np.int16)
    timings = []
    started = time.perf_counter()
    phases = []
    reference_raw = None
    for phase in (0, 160):  # Include a 10 ms shift of the 20 ms activity grid.
        phase_result = {'phase_samples': phase, 'labels': {}}
        for label, recordings in corpus.items():
            rows = []
            for path, values in recordings:
                stream = np.concatenate((lead, values, tail))
                results = measure(engine, stream, phase, timings)
                if label == 'positive' and reference_raw is None:
                    hit = next((row for row in results if row['detected']), None)
                    if hit:
                        end = round(hit['end_seconds'] * RATE)
                        reference_raw = wav_bytes(stream[end - WINDOW:end])
                rows.append({'file': path.name, 'split': annotations.get(path.name, {}).get('split', 'unknown'),
                             **summarize(results)})
            phase_result['labels'][label] = {
                'recordings': len(rows), 'detected_recordings': sum(row['detected_windows'] > 0 for row in rows),
                'windows': sum(row['windows'] for row in rows),
                'candidate_windows': sum(row['candidate_windows'] for row in rows), 'files': rows}
        phases.append(phase_result)
        print(json.dumps({'phase_samples': phase, **{label: {
            key: value for key, value in result.items() if key != 'files'}
            for label, result in phase_result['labels'].items()}}), flush=True)

    # Concatenation preserves every source sample and inserts no inter-file gaps.
    negatives = np.concatenate([lead] + [samples for _, samples in corpus['negative']] + [tail])
    negative_results = measure(engine, negatives, 0, timings)
    continuous = {'negative': {'duration_seconds': len(negatives) / RATE,
                               **summarize(negative_results)}}
    pieces = [lead]
    source_events = []
    cursor = len(lead)
    for index in range(max(map(len, corpus.values()))):
        for label in ('positive', 'negative'):
            if index >= len(corpus[label]):
                continue
            path, values = corpus[label][index]
            annotation = annotations.get(path.name, {}).get('preprocessing', {})
            if label == 'positive' and 'trim_start_seconds' in annotation:
                source_events.append({'file': path.name,
                    'start_seconds': cursor / RATE + annotation['trim_start_seconds'],
                    'end_seconds': cursor / RATE + annotation['trim_end_seconds']})
            pieces.append(values)
            cursor += len(values)
    pieces.append(tail)
    mixed = np.concatenate(pieces)
    mixed_results = measure(engine, mixed, 0, timings)
    hit_times = [row['end_seconds'] for row in mixed_results if row['detected']]
    for event in source_events:
        event['detected'] = any(event['end_seconds'] <= hit <= event['start_seconds'] + WINDOW / RATE
                                for hit in hit_times)
    unassigned_hits = [hit for hit in hit_times if not any(
        event['end_seconds'] <= hit <= event['start_seconds'] + WINDOW / RATE for event in source_events)]
    continuous['mixed'] = {'duration_seconds': len(mixed) / RATE,
        **summarize(mixed_results), 'annotated_positive_events': len(source_events),
        'detected_positive_events': sum(event['detected'] for event in source_events),
        'hit_windows_outside_positive_events': len(unassigned_hits), 'positive_events': source_events}
    silent = measure(engine, np.zeros(60 * RATE, dtype=np.int16), 0, timings)
    continuous['silence'] = {'duration_seconds': 60, **summarize(silent)}
    # Warm repeated identical snapshots must have exactly the same score despite
    # openWakeWord's randomized reset feature history.
    repeated = [engine.detect(reference_raw)['score'] for _ in range(5)] if reference_raw else []
    all_candidate_times = [elapsed for elapsed, candidate in timings if candidate]
    candidate_times = all_candidate_times[1:]
    gated_times = [elapsed for elapsed, candidate in timings if not candidate]
    report = {'created_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'LOCAL_PREPROCESSING_REGRESSION', 'model': engine.status(),
        'window_seconds': WINDOW / RATE, 'step_seconds': STEP / RATE,
        'warning': 'Includes training recordings and a previously reviewed small holdout; no new speaker, road, TV or field false-activation-rate claim.',
        'artifacts_sha256': before, 'isolated_recording_streams': phases,
        'continuous_recordings': continuous, 'identical_snapshot_scores': repeated,
        'identical_snapshot_is_deterministic': bool(repeated) and len(set(repeated)) == 1,
        'latency_seconds': {'first_request': timings[0][0],
            'first_candidate_with_model_load': all_candidate_times[0] if all_candidate_times else None,
            'warm_candidate_median': float(np.median(candidate_times)) if candidate_times else None,
            'warm_candidate_p95': float(np.percentile(candidate_times, 95)) if candidate_times else None,
            'gated_median': float(np.median(gated_times)) if gated_times else None},
        'elapsed_seconds': time.perf_counter() - started}
    report['model_artifacts_unchanged'] = before == artifact_hashes(engine)
    engine.close()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ('isolated_recording_streams', 'artifacts_sha256', 'continuous_recordings')}), flush=True)
    print(json.dumps({'continuous_recordings': {label: {key: value for key, value in row.items()
        if key not in ('positive_events', 'hit_end_seconds')} for label, row in continuous.items()}}), flush=True)


if __name__ == '__main__':
    main()
