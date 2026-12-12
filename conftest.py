"""Shared pytest fixtures for backend unit and integration tests."""

import base64
import cv2
import numpy as np
import pytest

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        AGENT_MODE="demo",
        VAD_ENGINE="mock",
        VAD_SPEECH_THRESHOLD=0.5,
        VAD_MIN_SPEECH_MS=64,
        VAD_SILENCE_ENDPOINT_MS=128,
        VIDEO_MIN_SAMPLE_INTERVAL_MS=50,
        VIDEO_MAX_BUFFER_FRAMES=4,
        VIDEO_HASH_DISTANCE_THRESHOLD=6,
        OPENAI_API_KEY="",
        GEMINI_API_KEY="",
    )


@pytest.fixture
def app(test_settings: Settings):
    return create_app(custom_settings=test_settings)


def make_sine_pcm16_b64(freq_hz: float = 440.0, duration_s: float = 0.25, amplitude: int = 8000, sample_rate: int = 16000) -> str:
    n = int(duration_s * sample_rate)
    t = np.arange(n, dtype=np.float32) / float(sample_rate)
    pcm = (amplitude * np.sin(2.0 * np.pi * freq_hz * t)).astype(np.int16)
    return base64.b64encode(pcm.tobytes()).decode("ascii")


def make_silence_pcm16_b64(duration_s: float = 0.25, sample_rate: int = 16000) -> str:
    n = int(duration_s * sample_rate)
    pcm = np.zeros(n, dtype=np.int16)
    return base64.b64encode(pcm.tobytes()).decode("ascii")


def make_synthetic_jpeg_b64(pattern: str = "gradient", width: int = 320, height: int = 240) -> str:
    img = np.zeros((height, width, 3), dtype=np.uint8)
    if pattern == "gradient":
        x = np.linspace(0, 255, width, dtype=np.uint8)
        img[:, :, 0] = x
        img[:, :, 2] = 255 - x
    elif pattern == "checker":
        for y in range(0, height, 20):
            for x in range(0, width, 20):
                if ((x // 20) + (y // 20)) % 2 == 0:
                    img[y : y + 20, x : x + 20] = (20, 220, 40)
    elif pattern == "stripes":
        for x in range(0, width, 24):
            if (x // 24) % 2 == 0:
                img[:, x : x + 24] = (240, 180, 30)
    ok, enc = cv2.imencode(".jpg", img)
    assert ok
    return base64.b64encode(enc.tobytes()).decode("ascii")
