# Performance & Benchmark Report

## Important Measurement Scope & Mode Labeling

All benchmark measurements below were executed in **`demo` mode** (`AGENT_MODE=demo`) using:
- **VAD Engine**: `silero-onnx` (real Silero VAD ONNX neural model on 512-sample 16 kHz frames)
- **Video Pipeline**: OpenCV resize (`320x240`), 64-bit `dHash`, Laplacian sharpness, and `DynamicVisualBuffer`
- **AI Provider**: `mock-multimodal-v1` (local deterministic streaming generator)
- **TTS Provider**: `mock-formant-tts` (local deterministic 16 kHz PCM16 streaming synthesizer)

**Honesty & Scope Note**: Demo-mode TTFAB and inference timings reflect the **local pipeline, WebSocket transport, VAD, visual buffering, clause chunking, and TTS streaming overhead** without external network or third-party cloud LLM/TTS latency. Live AI provider latency (`--mode live`) depends on external API keys (`OPENAI_API_KEY` or `GEMINI_API_KEY`), network RTT, and model selection, and could not be executed in this workspace because no paid API keys are configured.

---

## Challenge Target Evaluation (Demo Mode, 15 Iterations)

| Target | Threshold | Measured P95 | Measured Avg | Status |
|---|---|---|---|---|
| **Time to First Audio Byte (TTFAB)** | `< 500 ms` | **67.195 ms** | 61.433 ms | **PASS** (Demo Mode) |
| **Barge-In Cancellation Latency** | `< 150 ms` | **77.774 ms** | 61.640 ms | **PASS** (Demo Mode) |

---

## Detailed Percentile Breakdown (`benchmarks/results/benchmark_demo.json`)

Measured at `2026-12-12T15:50:41.718096+00:00`:

| Metric | Samples | Min (ms) | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **TTFAB** | 15 | 52.974 | 61.433 | 60.920 | 67.195 | 67.844 | 68.006 |
| **Barge-In Latency** | 15 | 40.077 | 61.640 | 59.684 | 77.774 | 83.090 | 84.419 |
| **VAD Processing (`silero-onnx`)** | 78 | 0.453 | 1.353 | 0.687 | 1.229 | 12.192 | 48.005 |
| **Video Frame Processing** | 30 | 2.033 | 4.247 | 2.667 | 4.064 | 34.971 | 47.341 |
| **AI Inference (Mock Stream)** | 15 | 48.706 | 56.491 | 56.814 | 62.328 | 63.427 | 63.702 |
| **Audio Chunk Delivery** | 2,865 | 0.316 | 0.626 | 0.564 | 1.131 | 1.291 | 4.311 |
| **WebSocket Message Processing** | 88 | 0.041 | 0.268 | 0.085 | 0.983 | 2.033 | 4.347 |

### Dynamic Visual Buffering Statistics

- **Total Frames Received**: 30 (10 distinct scenes repeated 3x each)
- **Frames Selected**: 10
- **Frames Discarded**: 20
- **Frame Retention Ratio**: **0.3333 (33.33%)**

---

## Reproducing Benchmarks

Run Demo Mode benchmark:
```bash
./backend/.venv/Scripts/python.exe benchmarks/benchmark.py --mode demo --iterations 15
```

Run Live AI Mode benchmark (requires `OPENAI_API_KEY` or `GEMINI_API_KEY` in `.env` and `AI_PROVIDER` configured):
```bash
./backend/.venv/Scripts/python.exe benchmarks/benchmark.py --mode live --iterations 10
```

Outputs are saved to:
- `benchmarks/results/benchmark_demo.json`
- `benchmarks/results/benchmark_demo.csv`
