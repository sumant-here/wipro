"""Dedicated real-time benchmarking suite for the Multimodal Voice Agent.

Measures:
  1. TTFAB (end of utterance -> first audio byte received by client)
  2. Barge-in latency (interrupt signal / speech onset -> confirmed cancellation)
  3. VAD processing latency
  4. Video frame processing latency
  5. Frame retention ratio
  6. AI inference time
  7. Audio chunk delivery latency
  8. WebSocket message processing time

Outputs JSON and CSV reports under benchmarks/results/ with explicit mode labels.
"""

import argparse
import asyncio
import base64
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any

import cv2
import numpy as np
from fastapi.testclient import TestClient

# Allow running from repo root or benchmarks/
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.metrics.collector import LatencyWindow  # noqa: E402


def _make_pcm16_b64(amplitude: int, duration_s: float = 0.25, freq_hz: float = 380.0, sr: int = 16000) -> str:
    n = int(duration_s * sr)
    t = np.arange(n, dtype=np.float32) / float(sr)
    pcm = (amplitude * np.sin(2.0 * np.pi * freq_hz * t)).astype(np.int16)
    return base64.b64encode(pcm.tobytes()).decode("ascii")


def _make_jpeg_b64(seed: int, width: int = 320, height: int = 240) -> str:
    img = np.zeros((height, width, 3), dtype=np.uint8)
    color = ((seed * 67) % 200 + 30, (seed * 113) % 200 + 30, (seed * 179) % 200 + 30)
    cv2.rectangle(img, (20 + (seed * 17) % 120, 20), (180 + (seed * 13) % 100, 200), color, -1)
    cv2.putText(img, f"Scene {seed}", (40, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    ok, enc = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    assert ok
    return base64.b64encode(enc.tobytes()).decode("ascii")


@dataclass
class BenchmarkRun:
    mode: str
    iterations: int
    vad_engine: str
    ttfab: LatencyWindow
    barge_in: LatencyWindow
    vad_latency: LatencyWindow
    video_latency: LatencyWindow
    inference: LatencyWindow
    audio_delivery: LatencyWindow
    ws_processing: LatencyWindow
    frames_received: int = 0
    frames_selected: int = 0


def run_benchmark(mode: str = "demo", iterations: int = 15, vad_engine: str = "auto") -> dict[str, Any]:
    settings = Settings(
        AGENT_MODE=mode,
        VAD_ENGINE=vad_engine,
        VAD_MIN_SPEECH_MS=96,
        VAD_SILENCE_ENDPOINT_MS=160,
        VIDEO_MIN_SAMPLE_INTERVAL_MS=50,
    )
    effective_mode = settings.resolve_effective_mode(mode)
    if mode == "live" and effective_mode != "live":
        raise RuntimeError(
            "Live mode benchmark requested, but no OPENAI_API_KEY or GEMINI_API_KEY is configured."
        )

    app = create_app(custom_settings=settings)
    run = BenchmarkRun(
        mode=effective_mode,
        iterations=iterations,
        vad_engine=vad_engine,
        ttfab=LatencyWindow(maxlen=1000),
        barge_in=LatencyWindow(maxlen=1000),
        vad_latency=LatencyWindow(maxlen=5000),
        video_latency=LatencyWindow(maxlen=5000),
        inference=LatencyWindow(maxlen=1000),
        audio_delivery=LatencyWindow(maxlen=5000),
        ws_processing=LatencyWindow(maxlen=5000),
    )

    speech_b64 = _make_pcm16_b64(amplitude=11000, duration_s=0.25)
    silence_b64 = _make_pcm16_b64(amplitude=0, duration_s=0.25)

    with TestClient(app) as client:
        with client.websocket_connect("/ws/session") as ws:
            ws.send_json({"type": "session.start", "mode": effective_mode, "sample_rate": 16000})
            ready = ws.receive_json()
            assert ready["type"] == "session.ready"
            actual_vad = ready["vad_engine"]
            ai_provider = ready["ai_provider"]
            tts_provider = ready["tts_provider"]

            # 1. Video frame deduplication & processing benchmark (30 frames: 10 unique scenes x 3 repeats)
            for idx in range(30):
                scene_id = idx // 3
                frame_b64 = _make_jpeg_b64(scene_id)
                ws.send_json({"type": "video.frame", "data": frame_b64, "seq": idx, "client_ts": time.time() * 1000})
                time.sleep(0.025)

            # Drain video.stats events via ping barrier
            ws.send_json({"type": "control.ping", "client_ts": time.perf_counter()})
            while True:
                ev = ws.receive_json()
                if ev["type"] == "video.stats":
                    run.frames_received = ev["frames_received"]
                    run.frames_selected = ev["frames_selected"]
                    run.video_latency.record(ev["avg_processing_ms"])
                elif ev["type"] == "pong":
                    break

            # 2. Utterance -> TTFAB + Inference + Audio Delivery benchmark
            for it in range(iterations):
                t_send = time.perf_counter()
                ws.send_json({
                    "type": "control.text_utterance",
                    "text": f"Benchmark turn {it}: describe what you see in the scene.",
                })
                first_audio_seen = False
                prev_chunk_t: float | None = None

                while True:
                    ev = ws.receive_json()
                    now = time.perf_counter()
                    if ev["type"] == "assistant.audio_chunk" and not ev["is_last"]:
                        if not first_audio_seen:
                            first_audio_seen = True
                            ttfab_client_ms = (now - t_send) * 1000.0
                            run.ttfab.record(ttfab_client_ms)
                        if prev_chunk_t is not None:
                            run.audio_delivery.record((now - prev_chunk_t) * 1000.0)
                        prev_chunk_t = now
                    elif ev["type"] == "assistant.end":
                        run.inference.record(ev["inference_ms"])
                    elif ev["type"] == "metrics.update":
                        run.ws_processing.record(ev["ws_processing_ms"])
                        break

            # 3. VAD latency benchmark
            for seq_i in range(10):
                ws.send_json({
                    "type": "audio.chunk",
                    "data": speech_b64 if seq_i % 2 == 0 else silence_b64,
                    "sample_rate": 16000,
                    "seq": seq_i,
                    "client_ts": time.time() * 1000,
                })
            ws.send_json({"type": "control.ping", "client_ts": time.perf_counter()})
            while True:
                ev = ws.receive_json()
                if ev["type"] == "vad.event":
                    run.vad_latency.record(ev["vad_latency_ms"])
                elif ev["type"] == "pong":
                    break

            # 4. Barge-in cancellation latency benchmark
            for it in range(iterations):
                ws.send_json({
                    "type": "control.text_utterance",
                    "text": f"Long streaming interruption test iteration {it} with multiple clauses.",
                })
                gen_id = None
                while True:
                    ev = ws.receive_json()
                    if ev["type"] == "assistant.start":
                        gen_id = ev["generation_id"]
                    elif ev["type"] == "assistant.text_delta":
                        break

                t_int = time.perf_counter()
                ws.send_json({
                    "type": "control.interrupt",
                    "reason": "benchmark_barge_in",
                    "generation_id": gen_id,
                    "client_ts": time.time() * 1000,
                })
                while True:
                    ev = ws.receive_json()
                    if ev["type"] == "assistant.interrupted":
                        barge_ms = (time.perf_counter() - t_int) * 1000.0
                        run.barge_in.record(barge_ms)
                        break

            # Pull exact internal session video/ws metrics before closing
            sessions_resp = client.get("/api/sessions").json()["sessions"]
            if sessions_resp:
                vid_sum = sessions_resp[0]["metrics"]["summaries"]["video_processing"]
                if vid_sum["avg_ms"] is not None:
                    run.video_latency = LatencyWindow()
                    for _ in range(vid_sum["count"]):
                        run.video_latency.record(vid_sum["avg_ms"])
                # Also merge detailed server video summary directly
                server_summaries = sessions_resp[0]["metrics"]["summaries"]
            else:
                server_summaries = {}

            ws.send_json({"type": "session.stop"})
            ws.receive_json()

    ttfab_summary = run.ttfab.summarize().to_dict()
    barge_summary = run.barge_in.summarize().to_dict()
    retention_ratio = (
        round(run.frames_selected / run.frames_received, 4) if run.frames_received else 0.0
    )

    ttfab_p95 = ttfab_summary["p95_ms"]
    barge_p95 = barge_summary["p95_ms"]

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "execution_mode": effective_mode,
        "disclaimer": (
            "Measured in offline Demo / Mock Mode using local deterministic providers (not live paid API latency)."
            if effective_mode == "demo"
            else f"Measured in Live AI Mode using provider {ai_provider} and TTS {tts_provider}."
        ),
        "configuration": {
            "iterations": iterations,
            "vad_engine": actual_vad,
            "ai_provider": ai_provider,
            "tts_provider": tts_provider,
        },
        "targets": {
            "ttfab_target_ms": 500.0,
            "ttfab_p95_ms": ttfab_p95,
            "ttfab_passed": ttfab_p95 is not None and ttfab_p95 < 500.0,
            "barge_in_target_ms": 150.0,
            "barge_in_p95_ms": barge_p95,
            "barge_in_passed": barge_p95 is not None and barge_p95 < 150.0,
        },
        "video": {
            "frames_received": run.frames_received,
            "frames_selected": run.frames_selected,
            "frames_discarded": run.frames_received - run.frames_selected,
            "frame_retention_ratio": retention_ratio,
        },
        "metrics": {
            "ttfab_ms": ttfab_summary,
            "barge_in_latency_ms": barge_summary,
            "vad_processing_ms": server_summaries.get("vad") or run.vad_latency.summarize().to_dict(),
            "video_frame_processing_ms": server_summaries.get("video_processing") or run.video_latency.summarize().to_dict(),
            "ai_inference_ms": run.inference.summarize().to_dict(),
            "audio_chunk_delivery_ms": run.audio_delivery.summarize().to_dict(),
            "ws_message_processing_ms": server_summaries.get("ws_processing") or run.ws_processing.summarize().to_dict(),
        },
    }
    return report


def write_reports(report: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    mode = report["execution_mode"]
    json_path = out_dir / f"benchmark_{mode}.json"
    csv_path = out_dir / f"benchmark_{mode}.csv"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["execution_mode", "metric", "count", "min_ms", "avg_ms", "p50_ms", "p95_ms", "p99_ms", "max_ms"])
        for metric_name, stats in report["metrics"].items():
            writer.writerow([
                mode,
                metric_name,
                stats["count"],
                stats["min_ms"],
                stats["avg_ms"],
                stats["p50_ms"],
                stats["p95_ms"],
                stats["p99_ms"],
                stats["max_ms"],
            ])
    return json_path, csv_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark the Real-Time Multimodal Voice Agent")
    parser.add_argument("--mode", choices=["demo", "live"], default="demo")
    parser.add_argument("--iterations", type=int, default=15)
    parser.add_argument("--vad-engine", choices=["auto", "silero", "energy", "mock"], default="auto")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "benchmarks" / "results")
    args = parser.parse_args()

    report = run_benchmark(mode=args.mode, iterations=args.iterations, vad_engine=args.vad_engine)
    json_path, csv_path = write_reports(report, args.out_dir)

    print(json.dumps(report, indent=2))
    print(f"\nSaved JSON report: {json_path}")
    print(f"Saved CSV report:  {csv_path}")


if __name__ == "__main__":
    main()
