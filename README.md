# Real-Time Multimodal Voice Agent — Sub-500ms Video-to-Speech Streaming

An event-driven, real-time multimodal voice agent capable of continuous microphone and webcam streaming, neural Voice Activity Detection (Silero VAD), dynamic visual frame deduplication, incremental multimodal text-to-speech streaming, and immediate barge-in interruption.

---

## 1. Project Overview & Challenge Problem Statement

Traditional voice assistants wait for complete speech transcription, full LLM generation, and full audio synthesis before speaking back, while sending redundant video frames that waste vision tokens and add latency.

This project addresses the **Wipro Challenge: Real-Time Multimodal Voice Agent (Sub-500ms Video-to-Speech Streaming)** with two core performance targets:
- **Time to First Audio Byte (TTFAB)**: `< 500 ms` from end of user utterance to first playable audio byte.
- **Barge-In Cancellation Latency**: `< 150 ms` from detected user speech onset (or manual interrupt) to confirmed cancellation of active generation and audio playback.

---

## 2. Key Features

- **Low-Latency Browser Media Capture & Playback**:
  - Live webcam preview and periodic JPEG sampling via `MediaDevices` + `<canvas>`.
  - Off-main-thread 16 kHz PCM16 microphone capture (`public/pcm-capture-processor.js`) and incremental playback (`public/pcm-playback-processor.js`) via Web Audio `AudioWorklet` (with `ScriptProcessor` / `AudioBufferSource` fallbacks).
- **Neural & Fallback Voice Activity Detection**:
  - Real `silero-vad` ONNX inference on 512-sample (32 ms) 16 kHz windows with a 160 ms pre-speech ring buffer, adaptive `EnergyVadEngine` fallback, and deterministic `MockVadEngine`.
- **Dynamic Visual Context Buffering**:
  - Resizes incoming frames to `320x240`, computes 64-bit `dHash` + thumbnail MAD + Laplacian sharpness, discards redundant/rate-limited/dark frames, and maintains a bounded rolling buffer of the highest-relevance frames.
- **Provider-Independent Multimodal AI & Streaming TTS**:
  - Abstract `MultimodalProvider` and `StreamingTtsProvider` interfaces with adapters for:
    - **Demo / Mock Mode** (`MockMultimodalProvider` + `MockStreamingTtsProvider`) — works 100% offline with zero paid API keys.
    - **Live AI Mode** (`OpenAIMultimodalProvider` + `OpenAIStreamingTtsProvider`, and `GeminiMultimodalProvider`) using official SDKs (`openai`, `google-genai`).
  - `IncrementalSentenceChunker` begins TTS synthesis on the very first speakable clause rather than waiting for full model completion.
- **Reliable Barge-In & Stale-Chunk Rejection**:
  - Monotonic `generation_id` tagging across orchestrator, outbound queue, WebSocket writer, and browser `AudioEngine` ensures cancelled turns cannot leak stale audio into newer responses.
- **Observability & Benchmarking**:
  - Real-time frontend telemetry dashboard, Prometheus `/metrics` endpoint, and `benchmarks/benchmark.py` exporting JSON & CSV percentile summaries (`min`, `avg`, `p50`, `p95`, `p99`, `max`).

---

## 3. Architecture

See [docs/architecture.md](docs/architecture.md) for the full Mermaid diagram and concurrency design, and [docs/api.md](docs/api.md) for the HTTP and WebSocket protocol specification.

High-level pipeline:
```
Browser (MediaDevices + AudioWorklet + WebSocket)
  ├── audio.chunk (16 kHz PCM16) ──> FastAPI audio_queue ──> Silero VAD & Endpointing
  ├── video.frame (JPEG)         ──> FastAPI video_queue ──> dHash & DynamicVisualBuffer
  └── control.interrupt          ──> InterruptionManager (cancels asyncio Task + purges queue)
                                            │
  Speech End ──> VoiceOrchestrator (VLM stream -> Clause Chunker -> Streaming TTS)
                                            │
  assistant.audio_chunk (generation_id) ────┴──> Browser AudioWorklet Player
```

---

## 4. Technology Stack

- **Frontend**: React 18, TypeScript, Vite, WebSocket API, Web Audio API (`AudioWorklet`), MediaDevices API, Lucide icons, Vitest, Testing Library, Playwright.
- **Backend**: Python 3.12, FastAPI, Uvicorn, WebSockets, `asyncio`, Pydantic v2, NumPy, OpenCV (`opencv-python-headless`), Silero VAD (`silero-vad`, `onnxruntime`, PyTorch CPU), `prometheus-client`, `openai`, `google-genai`, `pytest`, `pytest-asyncio`.
- **Infrastructure**: Docker, Docker Compose, Nginx, GitHub Actions CI.

---

## 5. Folder Structure

```text
wipro_challange/
├── backend/
│   ├── app/
│   │   ├── ai/              # Multimodal provider base, Mock, OpenAI, Gemini adapters
│   │   ├── api/             # FastAPI HTTP & WebSocket endpoints
│   │   ├── audio/           # PCM16 base64 encode/decode & resampling
│   │   ├── core/            # Pydantic Settings, structured logging, WS protocol schemas
│   │   ├── interruption/    # Barge-in manager & stale generation cancellation
│   │   ├── metrics/         # Session latency windows & Prometheus metrics
│   │   ├── orchestration/   # Streaming VLM -> clause chunker -> TTS orchestrator
│   │   ├── session/         # VoiceSession, bounded queues, ConversationManager
│   │   ├── tts/             # Streaming TTS base, clause chunker, Mock & OpenAI TTS
│   │   ├── vad/             # Silero ONNX, Energy, and Mock VAD + endpointing
│   │   └── video/           # DynamicVisualBuffer, dHash, HeuristicSemanticRanker
│   ├── tests/               # Pytest unit & WebSocket integration tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── e2e/                 # Playwright end-to-end browser tests
│   ├── public/              # AudioWorklet processors (capture & playback)
│   ├── src/
│   │   ├── audio/           # AudioEngine & unit tests
│   │   ├── components/      # CameraPanel, AudioPanel, ConversationPanel, PerformancePanel
│   │   ├── hooks/           # useVoiceAgent lifecycle hook
│   │   ├── services/        # Reconnecting WebSocket client
│   │   └── types/           # TypeScript protocol types
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── playwright.config.ts
├── benchmarks/
│   ├── benchmark.py         # Statistical benchmark runner (JSON + CSV)
│   └── results/             # Measured benchmark outputs
├── docs/
│   ├── architecture.md
│   ├── api.md
│   ├── demo_script.md
│   ├── performance.md
│   └── testing.md
├── scripts/
│   ├── run_all_tests.ps1    # Single command to run all tests on Windows
│   └── run_all_tests.sh     # Single command to run all tests on Linux/macOS
├── .github/workflows/ci.yml
├── .env.example
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

## 6. Installation & Setup

### Prerequisites
- Python 3.11+ (tested on Python 3.12.3)
- Node.js 20+ and npm (tested on Node v26.8.1 / npm 11.19.0)
- Optional: Docker & Docker Compose

### Backend Setup
```bash
python -m venv backend/.venv
# Windows PowerShell:
.\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
# Linux/macOS:
# backend/.venv/bin/pip install -r backend/requirements.txt
```

### Frontend Setup
```bash
cd frontend
npm install
npx playwright install chromium
```

### Environment Configuration
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
By default (`AGENT_MODE=auto` without API keys), the app runs in **Demo / Mock Mode** (`DEMO / MOCK MODE` badge shown clearly in UI).

To enable **Live AI Mode**, set credentials in `.env`:
- **OpenAI**:
  ```env
  AGENT_MODE=live
  AI_PROVIDER=openai
  TTS_PROVIDER=openai
  OPENAI_API_KEY=sk-...
  ```
- **Google Gemini** (with local or OpenAI TTS):
  ```env
  AGENT_MODE=live
  AI_PROVIDER=gemini
  TTS_PROVIDER=mock
  GEMINI_API_KEY=AIza...
  ```

---

## 7. Running the Application

### Local Development (Two Terminals)
1. **Start Backend** (from `backend/`):
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
2. **Start Frontend** (from `frontend/`):
   ```powershell
   cd frontend
   npm.cmd run dev
   ```
3. Open `http://localhost:5173` in Chrome or Edge.

### Docker Compose
```bash
docker compose up --build
```
- Frontend UI: `http://localhost:5173`
- Backend API & Healthcheck: `http://localhost:8000/health`
- Prometheus Metrics: `http://localhost:8000/metrics`

---

## 8. Running All Tests

Single command from the repository root:
- **Windows PowerShell**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\run_all_tests.ps1
  ```
- **Linux / macOS**:
  ```bash
  ./scripts/run_all_tests.sh
  ```

Latest observed results:
- Backend `pytest`: **13 passed** (0.84 s)
- Frontend `vitest`: **4 passed** (4.99 s)
- Frontend `tsc -b && vite build`: **succeeded** (4.70 s)
- Playwright Chromium E2E: **1 passed** (22.6 s)

See [docs/testing.md](docs/testing.md) for full details.

---

## 9. Running Benchmarks & Measured Performance

Run the benchmark script:
```powershell
.\backend\.venv\Scripts\python.exe benchmarks\benchmark.py --mode demo --iterations 15
```

### Measured Results (**Demo Mode**, 15 iterations, `silero-onnx` VAD)

> **Scope Note**: The figures below were measured in **Demo / Mock Mode** (`mock-multimodal-v1` + `mock-formant-tts` + real `silero-onnx` VAD + real OpenCV visual pipeline). They verify the local streaming pipeline overhead and do not represent external cloud VLM/TTS API latency.

- **TTFAB (`< 500 ms` target)**: Min `52.974 ms`, Avg `61.433 ms`, P50 `60.920 ms`, **P95 `67.195 ms`** (**PASS** in Demo Mode)
- **Barge-In Latency (`< 150 ms` target)**: Min `40.077 ms`, Avg `61.640 ms`, P50 `59.684 ms`, **P95 `77.774 ms`** (**PASS** in Demo Mode)
- **Silero VAD (`silero-onnx`)**: P50 `0.687 ms`, P95 `1.229 ms` (78 frames)
- **Video Frame Deduplication**: 30 frames -> 10 selected, 20 discarded (**33.33% retention ratio**; P50 `2.667 ms`, P95 `4.064 ms`)

See [docs/performance.md](docs/performance.md) and `benchmarks/results/` for CSV/JSON exports.

---

## 10. Known Limitations & Platform Notes

1. **Browser Permissions & HTTPS**: `navigator.mediaDevices.getUserMedia` requires a secure context (`https://`) when accessed from non-localhost remote origins. Local `http://localhost:5173` and `http://127.0.0.1:5173` work directly without HTTPS.
2. **Live AI Provider Verification**: OpenAI and Gemini provider adapters are implemented against the official `openai` and `google-genai` SDKs, but live cloud execution could not be benchmarked in this environment because no API keys are configured.
3. **Demo Mode Synthesis**: `MockStreamingTtsProvider` produces deterministic formant-modulated audio tones rather than neural speech synthesis, and `MockMultimodalProvider` uses OpenCV frame telemetry rather than a neural VLM.
4. **PowerShell Script Execution Policy**: On Windows systems with restricted PowerShell scripts, invoke `npm.cmd` / `npx.cmd` or `powershell -ExecutionPolicy Bypass -File .\scripts\run_all_tests.ps1`.

---

## 11. Future Improvements

- Add WebRTC (UDP) data/media transport option for lossy WAN environments.
- Plug a lightweight local ONNX CLIP/SigLIP embedder into `SemanticFrameRanker` for query-conditioned frame ranking.
- Add local Whisper / Piper or Kokoro ONNX adapters for fully offline neural STT and neural TTS.
- Record and attach a challenge demo video using [docs/demo_script.md](docs/demo_script.md).
