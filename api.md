# API & WebSocket Protocol Documentation

## HTTP REST Endpoints

### `GET /health`
Returns server liveness, active mode (`demo` or `live`), credential availability, and active session count.

Example response:
```json
{
  "status": "ok",
  "app": "Real-Time Multimodal Voice Agent",
  "version": "1.0.0",
  "mode": "demo",
  "live_credentials_available": false,
  "active_sessions": 0
}
```

### `GET /api/config`
Returns public runtime configuration (no secrets exposed).

### `GET /api/sessions`
Returns snapshots and live telemetry summaries of currently connected WebSocket sessions.

### `GET /metrics`
Exposes Prometheus-compatible metrics (`voice_agent_active_sessions`, `voice_agent_ttfab_seconds`, `voice_agent_barge_in_seconds`, `voice_agent_vad_latency_seconds`, `voice_agent_video_frames_total`, `voice_agent_audio_chunks_sent_total`, `voice_agent_interruptions_total`).

---

## WebSocket Endpoint: `WS /ws/session`

All messages are JSON objects validated via Pydantic v2 (`backend/app/core/protocol.py`), subject to `WS_MAX_MESSAGE_BYTES` (default 1 MiB).

### Client -> Server Messages

| `type` | Payload Fields | Purpose |
|---|---|---|
| `session.start` | `mode` (`auto`\|`demo`\|`live`), `sample_rate`, `client_ts` | Start or reconfigure session |
| `session.stop` | `client_ts` | Stop capture/generation cleanly |
| `session.config` | `mode`, `audio_enabled`, `video_enabled` | Toggle mic/cam or switch mode |
| `audio.chunk` | `data` (base64 PCM16), `sample_rate`, `seq`, `client_ts` | Stream microphone audio |
| `video.frame` | `data` (base64 JPEG), `width`, `height`, `seq`, `client_ts` | Stream webcam frame |
| `control.interrupt` | `reason`, `generation_id`, `client_ts` | Trigger immediate barge-in |
| `control.clear_history` | — | Clear conversation turns |
| `control.text_utterance` | `text`, `client_ts` | Submit text prompt through pipeline |
| `control.ping` | `client_ts` | Round-trip synchronization barrier |

### Server -> Client Events

| `type` | Payload Fields | Purpose |
|---|---|---|
| `session.ready` | `session_id`, `mode`, `ai_provider`, `tts_provider`, `vad_engine`, `live_available` | Session initialized |
| `session.stopped` | `session_id` | Session stopped |
| `vad.event` | `state`, `probability`, `speech_active`, `vad_latency_ms`, `server_ts` | VAD state transition / telemetry |
| `video.stats` | `frames_received`, `frames_selected`, `frames_discarded`, `retention_ratio`, `buffer_size`, `avg_processing_ms`, `last_selected_reason` | Visual buffer statistics |
| `transcript.user` | `turn_id`, `text`, `is_final`, `server_ts` | Transcribed or submitted user turn |
| `assistant.start` | `generation_id`, `turn_id`, `mode`, `provider`, `server_ts` | Begin response generation |
| `assistant.text_delta` | `generation_id`, `delta`, `full_text`, `seq`, `server_ts` | Streamed text token |
| `assistant.audio_chunk` | `generation_id`, `seq`, `data` (base64 PCM16), `sample_rate`, `channels`, `is_first`, `is_last`, `server_ts` | Streamed TTS audio chunk |
| `assistant.end` | `generation_id`, `full_text`, `total_chunks`, `inference_ms`, `ttfab_ms`, `server_ts` | Response completed |
| `assistant.interrupted` | `cancelled_generation_id`, `barge_in_latency_ms`, `discarded_chunks`, `reason`, `server_ts` | Barge-in cancellation confirmed |
| `metrics.update` | `ttfab_ms`, `barge_in_latency_ms`, `vad_latency_ms`, `inference_ms`, `audio_chunks_sent`, `ws_processing_ms`, `video_retention_ratio` | Real-time performance snapshot |
| `error` | `code`, `message`, `recoverable` | Recoverable or fatal protocol error |
| `pong` | `client_ts`, `server_ts` | Response to `control.ping` |
