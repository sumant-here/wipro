"""Tests for VAD speech/silence detection and endpointing."""

import numpy as np

from app.audio.buffer import decode_pcm16_base64
from app.vad.detector import EnergyVadEngine, MockVadEngine, SpeechEndpointDetector
from tests.conftest import make_silence_pcm16_b64, make_sine_pcm16_b64


def test_mock_vad_detects_speech_start_continue_and_end():
    detector = SpeechEndpointDetector(
        engine=MockVadEngine(),
        sample_rate=16000,
        speech_threshold=0.5,
        min_speech_ms=64,
        silence_endpoint_ms=128,
    )

    speech_pcm = decode_pcm16_base64(make_sine_pcm16_b64(duration_s=0.35, amplitude=10000), 16000, 16000)
    silence_pcm = decode_pcm16_base64(make_silence_pcm16_b64(duration_s=0.35), 16000, 16000)

    speech_events = detector.process_pcm16(speech_pcm)
    states_during_speech = [e.state for e in speech_events]
    assert "speech_start" in states_during_speech
    assert any(e.speech_active for e in speech_events)

    end_events = detector.process_pcm16(silence_pcm)
    states_during_silence = [e.state for e in end_events]
    assert "speech_end" in states_during_silence
    end_ev = next(e for e in end_events if e.state == "speech_end")
    assert end_ev.utterance_pcm is not None
    assert len(end_ev.utterance_pcm) > 0


def test_energy_vad_ignores_background_silence():
    detector = SpeechEndpointDetector(
        engine=EnergyVadEngine(),
        sample_rate=16000,
        speech_threshold=0.5,
        min_speech_ms=128,
        silence_endpoint_ms=256,
    )
    quiet_noise = (np.random.default_rng(42).normal(0, 40, size=16000)).astype(np.int16)
    events = detector.process_pcm16(quiet_noise)
    assert all(e.state == "silence" for e in events)
    assert all(not e.speech_active for e in events)
