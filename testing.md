# Testing Report

## Test Suites Overview

All automated tests can be executed with a single command:

- **Windows (PowerShell)**: `powershell -ExecutionPolicy Bypass -File .\scripts\run_all_tests.ps1`
- **Linux / macOS (Bash)**: `./scripts/run_all_tests.sh`

---

## Executed Results Summary

| Suite | Runner | Scope | Result | Duration |
|---|---|---|---|---|
| **Backend Unit & Integration** | `pytest` (`backend/tests/`) | WebSocket protocol, validation, error recovery, Silero/Energy/Mock VAD, dHash frame deduplication & buffer limits, conversation history, mock AI & streaming TTS ordering, barge-in cancellation & stale queue purge | **13 passed, 0 failed** | 0.84 s |
| **Frontend Unit & Component** | `vitest` (`frontend/src/**/*.test.*`) | `AudioEngine` PCM16 decoding, generation tracking, interruption & stale-chunk rejection; `App` dashboard render, session start/stop, WebSocket status, camera/mic permission denial handling | **4 passed, 0 failed** | 4.99 s |
| **Frontend Production Build** | `tsc -b && vite build` | Strict TypeScript type-checking and Vite bundle | **Succeeded** | 4.70 s |
| **End-to-End Browser** | `playwright` (`frontend/e2e/voice-agent.spec.ts`) | Real Chromium + fake webcam/mic streams -> FastAPI Uvicorn + Vite -> session start, frame ingestion, multimodal prompt, streaming audio chunks, TTFAB telemetry, barge-in interrupt, clean stop | **1 passed, 0 failed** | 22.6 s |

---

## Test Cases Covered

### Backend (`backend/tests/`)
1. `tests/test_ai_and_tts.py`:
   - `test_conversation_manager_enforces_history_window`
   - `test_mock_multimodal_provider_streams_and_uses_visual_context`
   - `test_mock_tts_streams_valid_pcm16_chunks`
   - `test_incremental_sentence_chunker_flushes_early_clauses`
2. `tests/test_interruption.py`:
   - `test_interruption_cancels_task_and_purges_stale_queue_items`
3. `tests/test_vad.py`:
   - `test_mock_vad_detects_speech_start_continue_and_end`
   - `test_energy_vad_ignores_background_silence`
4. `tests/test_video_selector.py`:
   - `test_duplicate_frames_are_discarded`
   - `test_scene_change_triggers_selection_and_respects_buffer_limit`
5. `tests/test_websocket_session.py`:
   - `test_health_and_config_endpoints`
   - `test_websocket_validation_and_error_recovery`
   - `test_websocket_multimodal_audio_video_and_streaming_tts_ordering`
   - `test_websocket_barge_in_cancels_active_generation`

### Frontend (`frontend/src/`)
1. `src/audio/AudioEngine.test.ts`:
   - PCM16 base64 -> Float32 decoding accuracy
   - Generation ID tracking, playback interruption, and stale-chunk rejection
2. `src/App.test.tsx`:
   - Dashboard rendering, WebSocket session start/stop, streaming audio chunk processing, manual barge-in + late stale-chunk rejection
   - Graceful handling of camera & microphone `NotAllowedError` permission denials

### Playwright E2E (`frontend/e2e/voice-agent.spec.ts`)
- Launches live FastAPI backend (`127.0.0.1:8000`) and Vite dev server (`127.0.0.1:5173`).
- Opens Chromium with `--use-fake-ui-for-media-stream` and `--use-fake-device-for-media-stream`.
- Starts session, verifies `WS: CONNECTED` and selected webcam frames > 0, submits a multimodal prompt, verifies `[Demo Mode]` response + audio chunks + TTFAB metric, triggers mid-stream barge-in via **Interrupt Assistant**, verifies barge-in metric, and stops session cleanly.
