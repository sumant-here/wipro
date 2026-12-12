# Challenge Demo Script & Submission Checklist

## 1. Step-by-Step Demo Recording Script

Follow this sequence when recording your submission walkthrough video:

### Part A — Startup & Architecture Overview (0:00 – 0:45)
1. Show the project structure (`backend/`, `frontend/`, `benchmarks/`, `docs/`).
2. Start the backend (`uvicorn app.main:app --host 0.0.0.0 --port 8000`) and frontend (`npm run dev` inside `frontend/`).
3. Open `http://localhost:5173` in Chrome/Edge and point out:
   - Connection badge (`WS: DISCONNECTED` -> `WS: CONNECTED`)
   - Mode indicator (`DEMO / MOCK MODE` or `LIVE AI MODE`)
   - Camera panel, Audio/VAD panel, Conversation panel, and Real-Time Telemetry panel.

### Part B — Real-Time Webcam, Mic & VAD Ingestion (0:45 – 1:45)
1. Click **Start Session** and accept browser camera + microphone permissions.
2. Point out the live webcam preview and watch `Selected Frames` vs total frames received:
   - Keep still for a few seconds and note that redundant frames are discarded (retention ratio drops below 100%).
   - Wave your hand or hold up an object in front of the camera and show `Last Trigger` switching to `visual_change` / `scene_change` and `Selected Frames` incrementing.
3. Speak briefly into the microphone and show the `Voice Activity` meter spiking and `Speech Detected` transitioning to `ACTIVE`.

### Part C — Multimodal Streaming & Low-Latency Audio (1:45 – 2:45)
1. Ask *"What do you see on my camera right now?"* (or type it into the prompt box if recording without mic loop).
2. Point out the streaming response appearing token-by-token while TTS audio plays incrementally.
3. Highlight the `TTFAB (< 500 ms)` telemetry tile and `Audio Chunks Rx` counter.

### Part D — Real-Time Barge-In Interruption (2:45 – 3:30)
1. Ask *"Give me a long multi-clause response so I can interrupt it."*
2. While the assistant badge reads `SPEAKING` and audio is playing, start speaking into the microphone (or click **Interrupt Assistant**).
3. Show immediate playback stop, `[Interrupted]` marker in the conversation history, `Barge-In (< 150 ms)` latency measurement, and `Stale Rejected` / clean next turn without stale audio bleeding through.

### Part E — Tests & Benchmarks (3:30 – 4:15)
1. Run `.\scripts\run_all_tests.ps1` (or `./scripts/run_all_tests.sh`) in the terminal to show backend pytest, frontend Vitest, and Playwright E2E tests passing.
2. Run `.\backend\.venv\Scripts\python.exe benchmarks\benchmark.py --mode demo --iterations 15` and show the JSON/CSV exports in `benchmarks/results/`.

---

## 2. Final Submission Checklist

- [ ] Git repository initialized, clean commit history, and `.env` excluded via `.gitignore` (no API keys committed).
- [ ] Backend and frontend start cleanly locally and via `docker compose up --build`.
- [ ] All automated tests pass (`scripts/run_all_tests.ps1` / `scripts/run_all_tests.sh`).
- [ ] Benchmark reports generated (`benchmarks/results/benchmark_demo.json` & `.csv`, plus optional `--mode live` if API keys are provided).
- [ ] Documentation reviewed (`README.md`, `docs/architecture.md`, `docs/api.md`, `docs/testing.md`, `docs/performance.md`).
- [ ] Demo video recorded, verified for audio/video clarity, and uploaded to submission portal.
- [ ] Repository URL and demo video link added to your final Wipro challenge submission form.
