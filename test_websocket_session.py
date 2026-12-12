"""End-to-end WebSocket backend integration tests (FastAPI TestClient)."""

import json
from fastapi.testclient import TestClient

from tests.conftest import make_silence_pcm16_b64, make_sine_pcm16_b64, make_synthetic_jpeg_b64


def test_health_and_config_endpoints(app):
    with TestClient(app) as client:
        r_health = client.get("/health")
        assert r_health.status_code == 200
        data = r_health.json()
        assert data["status"] == "ok"
        assert data["mode"] == "demo"

        r_cfg = client.get("/api/config")
        assert r_cfg.status_code == 200
        assert r_cfg.json()["audio_sample_rate"] == 16000

        r_metrics = client.get("/metrics")
        assert r_metrics.status_code == 200
        assert "voice_agent_active_sessions" in r_metrics.text


def test_websocket_validation_and_error_recovery(app):
    with TestClient(app) as client:
        with client.websocket_connect("/ws/session") as ws:
            # Invalid JSON recovers without disconnecting
            ws.send_text("{bad json")
            err = ws.receive_json()
            assert err["type"] == "error"
            assert err["code"] == "invalid_json"
            assert err["recoverable"] is True

            # Invalid schema recovers cleanly
            ws.send_json({"type": "audio.chunk", "data": "x", "sample_rate": 16000, "seq": -1, "client_ts": 1})
            err2 = ws.receive_json()
            assert err2["type"] == "error"
            assert err2["code"] == "invalid_message"

            # Valid ping still succeeds after errors
            ws.send_json({"type": "control.ping", "client_ts": 123.4})
            pong = ws.receive_json()
            assert pong["type"] == "pong"
            assert pong["client_ts"] == 123.4


def test_websocket_multimodal_audio_video_and_streaming_tts_ordering(app):
    with TestClient(app) as client:
        with client.websocket_connect("/ws/session") as ws:
            ws.send_json({"type": "session.start", "mode": "demo", "sample_rate": 16000})
            ready = ws.receive_json()
            assert ready["type"] == "session.ready"
            assert ready["mode"] == "demo"

            # Send 2 video frames (duplicate second frame)
            frame_b64 = make_synthetic_jpeg_b64("checker")
            ws.send_json({"type": "video.frame", "data": frame_b64, "seq": 0, "client_ts": 1000})
            vstat = ws.receive_json()
            assert vstat["type"] == "video.stats"
            assert vstat["frames_selected"] == 1

            # Send speech PCM followed by silence to trigger VAD + orchestrator
            ws.send_json({
                "type": "audio.chunk",
                "data": make_sine_pcm16_b64(duration_s=0.35, amplitude=12000),
                "sample_rate": 16000,
                "seq": 0,
                "client_ts": 1010,
            })
            ws.send_json({
                "type": "audio.chunk",
                "data": make_silence_pcm16_b64(duration_s=0.35),
                "sample_rate": 16000,
                "seq": 1,
                "client_ts": 1360,
            })

            events = []
            for _ in range(500):
                ev = ws.receive_json()
                events.append(ev)
                if ev["type"] == "metrics.update":
                    break

            types = [e["type"] for e in events]
            assert "vad.event" in types
            assert "transcript.user" in types
            assert "assistant.start" in types
            assert "assistant.text_delta" in types
            assert "assistant.audio_chunk" in types
            assert "assistant.end" in types

            audio_chunks = [e for e in events if e["type"] == "assistant.audio_chunk" and not e["is_last"]]
            assert len(audio_chunks) >= 1
            seqs = [c["seq"] for c in audio_chunks]
            assert seqs == list(range(len(audio_chunks)))

            ws.send_json({"type": "session.stop"})
            stopped = ws.receive_json()
            assert stopped["type"] == "session.stopped"


def test_websocket_barge_in_cancels_active_generation(app):
    with TestClient(app) as client:
        with client.websocket_connect("/ws/session") as ws:
            ws.send_json({"type": "session.start", "mode": "demo", "sample_rate": 16000})
            assert ws.receive_json()["type"] == "session.ready"

            ws.send_json({
                "type": "control.text_utterance",
                "text": "Give me a long multi-clause response so I can interrupt it.",
            })

            # Wait until assistant starts streaming
            gen_id = None
            for _ in range(30):
                ev = ws.receive_json()
                if ev["type"] == "assistant.start":
                    gen_id = ev["generation_id"]
                if ev["type"] == "assistant.text_delta":
                    break
            assert gen_id is not None

            ws.send_json({
                "type": "control.interrupt",
                "reason": "test_barge_in",
                "generation_id": gen_id,
                "client_ts": 2000,
            })

            interrupted = None
            for _ in range(500):
                ev = ws.receive_json()
                if ev["type"] == "assistant.interrupted":
                    interrupted = ev
                    break
                if ev["type"] == "assistant.end":
                    break
            assert interrupted is not None
            assert interrupted["cancelled_generation_id"] == gen_id
            assert interrupted["barge_in_latency_ms"] < 150.0
