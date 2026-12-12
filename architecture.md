# System Architecture

## Overview

The **Real-Time Multimodal Voice Agent** is built as an event-driven, non-blocking asynchronous streaming pipeline spanning a React/TypeScript browser client (using Web Audio `AudioWorklet` and `MediaDevices`) and a FastAPI/Python backend connected over a typed WebSocket protocol.

## End-to-End Pipeline Diagram

```mermaid
flowchart LR
    subgraph Browser["Browser Client (React + TypeScript)"]
        CAM["Webcam (MediaDevices)"] --> CANVAS["Canvas JPEG Sampler"]
        MIC["Microphone (MediaDevices)"] --> CAP["AudioWorklet Capture (16 kHz PCM16)"]
        PLAYER["AudioWorklet / WebAudio Player"] --> SPK["Speaker Output"]
        UI["Dashboard & Controls"]
    end

    subgraph Backend["FastAPI Async Backend"]
        WS["WebSocket /ws/session"]
        AQ["Bounded Audio Queue (max 64)"]
        VQ["Bounded Video Queue (max 16)"]
        OQ["Bounded Outbound Queue (max 256)"]

        VAD["SpeechEndpointDetector (Silero / Energy / Mock VAD)"]
        VIS["DynamicVisualBuffer (Resize + dHash + Semantic Ranker)"]
        CONV["ConversationManager (Bounded History)"]
        INT["InterruptionManager (Generation ID + Task Cancel)"]
        ORCH["VoiceOrchestrator (Streaming VLM + Clause Chunker)"]
        TTS["StreamingTtsProvider (Mock Formant / OpenAI PCM)"]
        MET["SessionMetrics & Prometheus /metrics"]
    end

    CAP -- "audio.chunk" --> WS
    CANVAS -- "video.frame" --> WS
    UI -- "control.* / session.*" --> WS

    WS --> AQ --> VAD
    WS --> VQ --> VIS
    VAD -- "speech_onset -> barge-in" --> INT
    VAD -- "speech_end (utterance PCM)" --> ORCH
    VIS -- "top-k visual frames" --> ORCH
    CONV <--> ORCH
    INT <--> ORCH
    ORCH -- "clause deltas" --> TTS
    TTS -- "assistant.audio_chunk" --> OQ --> WS
    ORCH -- "assistant.text_delta" --> OQ
    INT -- "purge stale gen_id" --> OQ
    ORCH --> MET
    VAD --> MET
    VIS --> MET
    WS -- "PCM16 chunks + events" --> PLAYER
    WS -- "telemetry & transcripts" --> UI
```

## Key Low-Latency Design Decisions

1. **In-Memory Bounded `asyncio.Queue` Pipelines**: Audio (`maxsize=64`), video (`maxsize=16`), and outbound (`maxsize=256`) queues operate independently in memory with oldest-frame eviction under backpressure, ensuring video processing never stalls real-time audio or VAD.
2. **AudioWorklet Off-Main-Thread Processing**: Browser microphone capture downsamples to 16 kHz PCM16 inside `pcm-capture-processor.js`, and playback runs inside `pcm-playback-processor.js` so UI rendering never causes audio glitches and barge-in clears playback directly on the audio thread.
3. **512-Sample Framing for Silero VAD**: Incoming PCM16 chunks of arbitrary size are re-framed into exact 512-sample (32 ms at 16 kHz) windows with a 160 ms pre-speech ring buffer so word onsets are preserved while short clicks are filtered.
4. **Dynamic Visual Context Buffering**: Frames are resized to `320x240`, scored for sharpness (Laplacian variance) and perceptual change (`64-bit dHash` Hamming distance), and filtered against rate limits and duplicate thresholds before entering the bounded `6`-frame rolling visual buffer.
5. **Early Clause-Level TTS Streaming**: `IncrementalSentenceChunker` flushes speakable clauses on punctuation or comma boundaries instead of waiting for full LLM completion, minimizing Time to First Audio Byte (TTFAB).
6. **Generation-ID Stale-Chunk Rejection**: Every response turn has a monotonic `generation_id`. On barge-in (from VAD speech onset or manual interrupt), `InterruptionManager` clears the active ID, cancels the running `asyncio.Task`, purges queued outbound chunks with the stale ID, and both backend writer and frontend `AudioEngine` drop any late-arriving chunks matching cancelled IDs.
