import asyncio
import io
from pathlib import Path
import sys
import wave

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.calibration import Calibration


def wav(rate=16000, seconds=1):
    raw = io.BytesIO()
    with wave.open(raw, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b'\0\0' * int(rate * seconds))
    return raw.getvalue()


def test_recordings_stay_local_and_validate_format(tmp_path):
    service = Calibration(tmp_path / 'data', tmp_path / 'models', tmp_path / 'missing.py')
    assert service.save('positive', wav())['positive'] == 1
    assert service.save('negative', wav())['negative'] == 1
    for kind, raw in [('../escape', wav()), ('positive', b'broken'),
                      ('positive', wav(22050)), ('positive', wav(seconds=.1)),
                      ('positive', wav(seconds=6))]:
        with pytest.raises(ValueError): service.save(kind, raw)
    assert not (tmp_path / 'escape').exists()
    with pytest.raises(ValueError, match='20 ejemplos'):
        service.start()
    assert service.status()['training']['state'] == 'idle'


def test_training_job_completes_without_promoting_active_model(tmp_path):
    # Exercise subprocess lifecycle using a tiny isolated trainer, not a model
    # quality test. Actual model validation is recorded in its pilot reports.
    script = tmp_path / 'scripts' / 'wakeword' / 'train.py'
    script.parent.mkdir(parents=True)
    script.write_text('print("isolated training lifecycle")', encoding='utf-8')
    service = Calibration(tmp_path / 'data', tmp_path / 'models', script)
    for _ in range(20):
        service.save('positive', wav())
        service.save('negative', wav())
    async def run():
        assert service.start()['training']['state'] == 'running'
        with pytest.raises(ValueError): service.start()
        with pytest.raises(ValueError): service.save('positive', wav())
        await service.task
        assert service.status()['training']['state'] == 'complete'
        assert not (tmp_path / 'models' / 'bobik.onnx').exists()
        await service.shutdown()
    asyncio.run(run())


def test_training_validation_error_is_readable_without_exposing_paths(tmp_path):
    script = tmp_path / 'scripts' / 'wakeword' / 'train.py'
    script.parent.mkdir(parents=True)
    script.write_text('raise ValueError("Muestra abc.wav: graba BOBIK una sola vez")', encoding='utf8')
    service = Calibration(tmp_path / 'data', tmp_path / 'models', script)
    for _ in range(20):
        service.save('positive', wav())
        service.save('negative', wav())
    async def run():
        service.start()
        await service.task
        result = service.status()['training']
        assert result['state'] == 'error'
        assert result['detail'] == 'Muestra abc.wav: graba BOBIK una sola vez'
        assert str(tmp_path) not in result['detail']
    asyncio.run(run())
