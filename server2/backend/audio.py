"""Offline speech adapters. Models are never downloaded during inference."""
import importlib.util
import io
import json
import queue
import re
import threading
import time
import wave
from collections import deque
from pathlib import Path


def installed(module):
    return importlib.util.find_spec(module) is not None


def bilingual_language_detection(detected):
    """Select only Spanish/Ukrainian from Whisper's acoustic probabilities.

    Restrict detection before decoding text, rather than relabelling a Polish
    transcription afterwards. Keep original probabilities (no false confidence).
    """
    _, _, probabilities = detected
    allowed = [(language, probability) for language, probability in probabilities
               if language in ('es', 'uk')]
    if not allowed:
        raise RuntimeError('Whisper requiere un modelo multilingüe con español y ucraniano.')
    language, probability = max(allowed, key=lambda item: item[1])
    return language, probability, allowed


class Audio:
    def __init__(self, root, settings, *, lite=False):
        self.root, self.settings = root, settings
        self.lite = lite
        self._whisper = None
        self._voices = {}
        self.stt_lock = threading.Lock()
        self.tts_lock = threading.Lock()
        self.wake_stop = threading.Event()
        self.wake_thread = None
        self.state = 'idle'
        self.last_error = None
        self.last_transcription = ''
        self.conversation_id = None
        self.input_stream = None
        self.output_stream = None

    def wake_model_path(self):
        folder = self.root / 'wakeword'
        if self.settings().get('wake_model') == 'user_candidate':
            return folder / 'bobik_user_candidate.onnx'
        for name in ('bobik.onnx', 'bobik_experimental_v3.onnx', 'bobik_experimental_v2.onnx', 'bobik_experimental.onnx'):
            candidate = folder / name
            if candidate.is_file():
                return candidate
        return folder / 'bobik.onnx'

    def speakers(self, voice):
        """Read the installed model's official speaker map, without loading ONNX."""
        try:
            config = json.loads((self.root / 'piper' / (voice + '.onnx.json')).read_text(encoding='utf-8'))
            mapping = config.get('speaker_id_map', {})
            return [{'id': int(value), 'name': name} for name, value in mapping.items()]
        except (OSError, ValueError, TypeError, AttributeError):
            return []

    def status(self):
        voice = self.settings()['voice']
        piper = self.root / 'piper' / (voice + '.onnx')
        whisper = self.root / 'whisper'
        wake_model = self.wake_model_path()
        wake_features = all((self.root / 'wakeword' / name).is_file()
                            for name in ('melspectrogram.onnx', 'embedding_model.onnx'))
        return {
            'stt': {'engine': 'faster-whisper', 'device': 'cpu', 'compute_type': 'int8',
                    'available': installed('faster_whisper') and (whisper / 'model.bin').is_file(),
                    'model_present': (whisper / 'model.bin').is_file()},
            'tts': {'engine': 'piper', 'available': (installed('piper_tts') or installed('piper')) and piper.is_file() and Path(str(piper) + '.json').is_file(),
                    'voices': [p.stem for p in (self.root / 'piper').glob('*.onnx') if Path(str(p) + '.json').is_file()],
                    'speakers': self.speakers(voice),
                    'voice_speakers': {p.stem: self.speakers(p.stem) for p in (self.root / 'piper').glob('*.onnx')},
                    'streaming': False},
            'wakeword': {'running': bool(self.wake_thread and self.wake_thread.is_alive()),
                         'engine': self.settings()['wake_engine'], 'state': self.state,
                         'openwakeword_available': installed('openwakeword') and wake_model.is_file() and wake_features,
                         'model': wake_model.stem if wake_model.is_file() else None,
                         'validation': 'synthetic_only_experimental' if 'experimental' in wake_model.stem else 'custom_model_unverified',
                         'user_candidate_available': (self.root / 'wakeword' / 'bobik_user_candidate.onnx').is_file(),
                         'error': self.last_error, 'last_transcription': self.last_transcription,
                         'conversation_id': self.conversation_id},
            'settings': self.settings(),
        }

    def transcribe(self, raw):
        if not self.status()['stt']['available']:
            raise RuntimeError('Falta faster-whisper o el modelo local. Ejecuta la descarga explícita de Whisper.')
        # Accept WAV from WebAudio and WebM/Ogg from MediaRecorder (PyAV decoder).
        with self.stt_lock:
            if self._whisper is None:
                from faster_whisper import WhisperModel
                class BilingualWhisper(WhisperModel):
                    def detect_language(self, *args, **kwargs):
                        return bilingual_language_detection(super().detect_language(*args, **kwargs))

                self._whisper = BilingualWhisper(str(self.root / 'whisper'), device='cpu', compute_type='int8',
                                                cpu_threads=2 if self.lite else 4, local_files_only=True,
                                                **({'num_workers': 1} if self.lite else {}))
            cfg = self.settings()
            language = cfg.get('language', 'es')
            # Keep auto-detection neutral; a Spanish prompt biases Ukrainian clips.
            prompt = {'es': 'Conversación con BOBIK, asistente personal.',
                      'uk': 'Розмова з Бобіком, особистим помічником.'}.get(language)
            segments, info = self._whisper.transcribe(io.BytesIO(raw), language=None if language == 'auto' else language,
                vad_filter=True, beam_size=1 if self.lite else 3, condition_on_previous_text=False, initial_prompt=prompt)
            result = [{'text': s.text.strip(), 'start': s.start, 'end': s.end} for s in segments]
        return {'text': ' '.join(s['text'] for s in result).strip(), 'language': info.language, 'segments': result}

    @staticmethod
    def _piper_api():
        if installed('piper_tts'):
            from piper_tts import PiperVoice, SynthesisConfig
        else:
            from piper import PiperVoice, SynthesisConfig
        return PiperVoice, SynthesisConfig

    def _cached_voice(self, voice_id, voice_class):
        """Caller holds tts_lock, including during startup preloading."""
        if voice_id not in self._voices:
            # Bound memory to the currently selected voice.
            self._voices.clear()
            path = self.root / 'piper' / (voice_id + '.onnx')
            if self.lite:
                import onnxruntime as ort
                if installed('piper_tts'):
                    from piper_tts.config import PiperConfig
                else:
                    from piper.config import PiperConfig
                options = ort.SessionOptions()
                options.intra_op_num_threads = 1
                options.inter_op_num_threads = 1
                options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                self._voices[voice_id] = voice_class(
                    session=ort.InferenceSession(str(path), sess_options=options, providers=['CPUExecutionProvider']),
                    config=PiperConfig.from_dict(json.loads(Path(str(path) + '.json').read_text(encoding='utf-8'))))
            else:
                self._voices[voice_id] = voice_class.load(str(path))
        return self._voices[voice_id]

    def warm_tts(self):
        """Load the configured local voice without synthesizing or playing audio.

        Startup may call this in a worker thread. Inference uses the same lock
        and cached object, so a simultaneous first request cannot load it twice.
        Missing/disabled voices remain opt-in and never trigger a download.
        """
        cfg = self.settings()
        if not cfg['tts_enabled'] or not self.status()['tts']['available']:
            return False
        voice_class, _ = self._piper_api()
        with self.tts_lock:
            self._cached_voice(cfg['voice'], voice_class)
        return True

    def synthesize(self, text, *, language=None):
        cfg = dict(self.settings())
        if language is not None:
            if language not in ('es', 'uk'):
                raise ValueError('Idioma de prueba no permitido')
            cfg['language'] = language
        # In bilingual mode retain the chosen Spanish voice for Latin text and
        # use the installed Ukrainian model for Cyrillic replies.
        if cfg.get('language') == 'uk' or cfg.get('language') == 'auto' and re.search(r'[\u0400-\u04ff]', text):
            if cfg.get('ukrainian_voice'):
                cfg.update(voice=cfg['ukrainian_voice'], speaker_id=cfg.get('ukrainian_speaker_id'))
            elif not cfg['voice'].startswith('uk_UA-'):
                cfg.update(voice='uk_UA-ukrainian_tts-medium', speaker_id=cfg.get('ukrainian_speaker_id'))
            elif cfg.get('ukrainian_speaker_id') is not None:
                cfg['speaker_id'] = cfg['ukrainian_speaker_id']
        # This official text-phoneme model has a lowercase-only alphabet.
        # Normalize speech input so sentence-initial letters are not dropped.
        if cfg['voice'] == 'uk_UA-ukrainian_tts-medium':
            text = text.lower()
        if not cfg['tts_enabled']:
            raise RuntimeError('Activa Piper en Ajustes de voz')
        selected = self.root / 'piper' / (cfg['voice'] + '.onnx')
        if not (installed('piper_tts') or installed('piper')) or not selected.is_file() or not Path(str(selected) + '.json').is_file():
            raise RuntimeError('Falta Piper o la voz local seleccionada con su archivo JSON')
        PiperVoice, SynthesisConfig = self._piper_api()
        with self.tts_lock:
            voice_id = cfg['voice']
            speaker_id = cfg.get('speaker_id')
            speakers = self.speakers(voice_id)
            if speaker_id is not None and speaker_id not in {item['id'] for item in speakers}:
                raise RuntimeError('El hablante no pertenece a la voz seleccionada; vuelve a seleccionarlo en Ajustes')
            voice = self._cached_voice(voice_id, PiperVoice)
            out = io.BytesIO()
            with wave.open(out, 'wb') as wav:
                voice.synthesize_wav(text, wav, syn_config=SynthesisConfig(
                    length_scale=1 / cfg['speed'], volume=cfg['volume'], speaker_id=speaker_id))
            return out.getvalue()

    def devices(self):
        if not installed('sounddevice'):
            return {'available': False, 'devices': [], 'error': 'Falta sounddevice'}
        import sounddevice as sd
        try:
            devices = [{'id': i, 'name': d['name']} for i, d in enumerate(sd.query_devices()) if d['max_input_channels'] > 0]
            return {'available': True, 'devices': devices, 'default_input': int(sd.default.device[0])}
        except Exception:
            return {'available': False, 'devices': [], 'error': 'No se pudo consultar el hardware de audio'}

    @staticmethod
    def wav(pcm):
        out = io.BytesIO()
        with wave.open(out, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(pcm)
        return out.getvalue()

    @staticmethod
    def wake_command(text):
        name = r'\b(?:b[oó]bik|боб[іи]к)\b'
        hit = bool(re.search(name, text, re.I))
        command = re.sub(r'^.*?' + name + r'[,.!?: ]*', '', text, flags=re.I).strip() if hit else ''
        return hit, command

    def start_wake(self, answer):
        if self.wake_thread and self.wake_thread.is_alive():
            if self.wake_stop.is_set():
                raise RuntimeError('La sesión de voz anterior está terminando. Espera un momento antes de activarla otra vez.')
            return
        if not installed('sounddevice') or not self.status()['stt']['available']:
            raise RuntimeError('Activación PC requiere sounddevice, faster-whisper y el modelo Whisper local')
        if self.settings()['wake_engine'] == 'openwakeword' and not self.status()['wakeword']['openwakeword_available']:
            raise RuntimeError('Falta openWakeWord, el modelo BOBIK o sus modelos de características locales. Consulta docs/WAKEWORD_LOCAL.md.')
        import sounddevice as sd
        try:
            sd.check_input_settings(device=self.settings()['input_device'], channels=1, dtype='int16', samplerate=16000)
        except Exception:
            raise RuntimeError('No hay micrófono compatible seleccionado. Detecta los dispositivos en Ajustes y elige una entrada PCM mono 16 kHz.') from None
        self.wake_stop.clear()
        self.last_error = None
        self.state = 'starting'
        self.wake_thread = threading.Thread(target=self._listen, args=(answer,), daemon=True, name='bobik-wake')
        self.wake_thread.start()

    def stop_wake(self):
        self.wake_stop.set()
        # Release hardware immediately even if CPU transcription is finishing.
        if self.input_stream is not None:
            try:
                self.input_stream.abort()
                self.input_stream.close()
            except Exception:
                pass
            self.input_stream = None
        if self.output_stream is not None:
            try:
                self.output_stream.abort()
                self.output_stream.close()
            except Exception:
                pass
            self.output_stream = None
        if self.wake_thread:
            self.wake_thread.join(timeout=0.15)

    def _record_command(self, chunks, threshold):
        """Bounded local recording ending on silence, with a short pre-roll.

        This is only an endpoint detector; Whisper's local VAD still validates
        the recording. Durations use audio samples rather than callback timing.
        """
        import numpy as np
        pre_roll = deque(maxlen=4)
        parts = []
        heard = False
        captured = quiet = waiting = 0
        # A stopped/disconnected device must not leave the voice thread waiting.
        deadline = time.monotonic() + 13
        while not self.wake_stop.is_set() and time.monotonic() < deadline:
            try:
                frame = chunks.get(timeout=0.1)
            except queue.Empty:
                continue
            values = np.frombuffer(frame, dtype=np.int16).astype(np.float32)
            if not len(values):
                continue
            loud = float(np.sqrt(np.mean(values * values))) >= threshold
            if not heard:
                pre_roll.append(frame)
                waiting += len(values)
                if loud:
                    heard = True
                    parts.extend(pre_roll)
                elif waiting >= 4 * 16000:
                    break
                continue
            parts.append(frame)
            captured += len(values)
            quiet = 0 if loud else quiet + len(values)
            if quiet >= int(0.72 * 16000) or captured >= 9 * 16000:
                break
        return b''.join(parts) if heard and not self.wake_stop.is_set() else b''

    def _play(self, raw, sd):
        """Own the output stream so stop only interrupts BOBIK's playback."""
        with wave.open(io.BytesIO(raw), 'rb') as wav:
            if wav.getsampwidth() != 2:
                raise RuntimeError('El audio de Piper no es PCM de 16 bits')
            if self.wake_stop.is_set():
                return
            with sd.RawOutputStream(samplerate=wav.getframerate(), channels=wav.getnchannels(), dtype='int16') as stream:
                self.output_stream = stream
                try:
                    frames = max(1, wav.getframerate() // 10)
                    while not self.wake_stop.is_set():
                        block = wav.readframes(frames)
                        if not block:
                            break
                        stream.write(block)
                finally:
                    self.output_stream = None

    def _listen(self, answer):
        import numpy as np
        import sounddevice as sd
        chunks = queue.Queue(maxsize=64)
        accepting = threading.Event()
        accepting.set()
        def capture(indata, frames, timing, status):
            if not accepting.is_set() or self.wake_stop.is_set():
                return
            try:
                chunks.put_nowait(bytes(indata))
            except queue.Full:
                pass
        def collect(seconds):
            parts = []
            until = time.monotonic() + seconds
            while not self.wake_stop.is_set() and time.monotonic() < until:
                try:
                    parts.append(chunks.get(timeout=0.1))
                except queue.Empty:
                    pass
            return b''.join(parts)
        try:
            detector = None
            if self.settings()['wake_engine'] == 'openwakeword':
                from openwakeword.model import Model
                folder = self.root / 'wakeword'
                model = self.wake_model_path()
                detector = Model(wakeword_models=[str(model)], inference_framework='onnx',
                    melspec_model_path=str(folder / 'melspectrogram.onnx'),
                    embedding_model_path=str(folder / 'embedding_model.onnx'))
            # Closing this context releases the microphone on stop/error.
            with sd.RawInputStream(samplerate=16000, channels=1, dtype='int16', blocksize=1280,
                                   device=self.settings()['input_device'], callback=capture) as stream:
                self.input_stream = stream
                while not self.wake_stop.is_set():
                    self.state = 'wake_listening'
                    raw = collect(0.08 if detector else 3)
                    if self.wake_stop.is_set():
                        break
                    if not raw:
                        continue
                    if detector:
                        values = np.frombuffer(raw, dtype=np.int16)
                        scores = []
                        for index in range(0, len(values) - 1279, 1280):
                            scores.extend(detector.predict(values[index:index + 1280]).values())
                        hit = bool(scores) and max(scores) >= self.settings()['sensitivity']
                        text = ''
                    else:
                        text = self.transcribe(self.wav(raw))['text']
                        hit, _ = self.wake_command(text)
                    if not hit:
                        continue
                    self.last_error = None
                    self.state = 'listening'
                    try:
                        _, command = self.wake_command(text)
                        if not command:
                            # End the command on silence rather than waiting a
                            # fixed seven seconds after every short request.
                            pcm = self._record_command(chunks, threshold=180)
                            accepting.clear()
                            if pcm and not self.wake_stop.is_set():
                                self.state = 'transcribing'
                                command = self.transcribe(self.wav(pcm))['text']
                                said_wake, after_wake = self.wake_command(command)
                                if said_wake:
                                    command = after_wake
                        accepting.clear()
                        if self.wake_stop.is_set() or not command.strip():
                            continue
                        self.last_transcription = command
                        self.state = 'thinking'
                        result, cid = answer(command)
                        self.conversation_id = cid
                        if self.settings()['tts_enabled'] and not self.wake_stop.is_set() and result.strip():
                            self.state = 'synthesizing'
                            audio = self.synthesize(result[:5000])
                            if not self.wake_stop.is_set():
                                self.state = 'speaking'
                                self._play(audio, sd)
                    except Exception:
                        if not self.wake_stop.is_set():
                            # A temporary provider/TTS failure must not disable
                            # the activation word and require a manual restart.
                            self.last_error = 'No se pudo completar esta respuesta de voz. Revisa proveedor, Whisper y Piper; puedes volver a decir BOBIK.'
                    finally:
                        accepting.clear()
                        # Allow the last output samples/room echo to finish
                        # before accepting new microphone frames.
                        if not self.wake_stop.is_set():
                            self.wake_stop.wait(0.25)
                        while not chunks.empty():
                            try:
                                chunks.get_nowait()
                            except queue.Empty:
                                break
                        if detector:
                            detector.reset()
                        accepting.set()
        except Exception:
            if not self.wake_stop.is_set():
                self.last_error = 'Error de voz PC. Comprueba modelo local, dispositivo y proveedor en Ajustes.'
        finally:
            self.input_stream = None
            self.output_stream = None
            self.state = 'idle'
