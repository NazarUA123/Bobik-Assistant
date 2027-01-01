# src/backend/voice/vad.py
"""Detector de actividad de voz (VAD) usando webrtcvad."""

import webrtcvad
import wave

class VAD:
    def __init__(self, aggressiveness: int = 3, sample_rate: int = 16000, frame_duration_ms: int = 30):
        self.vad = webrtcvad.Vad(aggressiveness)
        self.sample_rate = sample_rate
        self.frame_duration_ms = frame_duration_ms

    def read_wave(self, path: str):
        with wave.open(path, "rb") as wf:
            assert wf.getsampwidth() == 2
            assert wf.getframerate() == self.sample_rate
            frames = wf.readframes(wf.getnframes())
        return frames

    def frames(self, audio: bytes):
        frame_length = int(self.sample_rate * self.frame_duration_ms / 1000) * 2
        for i in range(0, len(audio), frame_length):
            yield audio[i : i + frame_length]

    def is_speech(self, frame: bytes) -> bool:
        return self.vad.is_speech(frame, self.sample_rate)

    def detect(self, audio: bytes):
        for frame in self.frames(audio):
            yield self.is_speech(frame)
