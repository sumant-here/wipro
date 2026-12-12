"""Tests for conversation context, mock AI multimodal provider, and streaming TTS."""

import pytest

from app.ai.base import MultimodalInput
from app.ai.mock_provider import MockMultimodalProvider
from app.session.conversation import ConversationManager
from app.tts.mock_tts import MockStreamingTtsProvider
from app.tts.sentence_chunker import IncrementalSentenceChunker
from app.video.selector import DynamicVisualBuffer
from tests.conftest import make_synthetic_jpeg_b64


def test_conversation_manager_enforces_history_window():
    cm = ConversationManager(max_turns=2)
    for i in range(5):
        cm.add_user_turn(f"question {i}", frame_seqs=[i])
        cm.add_assistant_turn(f"answer {i}")
    recent = cm.get_recent_turns()
    assert len(recent) == 4  # 2 turns * 2 messages
    assert recent[0].text == "question 3"
    assert recent[-1].text == "answer 4"


@pytest.mark.asyncio
async def test_mock_multimodal_provider_streams_and_uses_visual_context():
    buf = DynamicVisualBuffer()
    buf.ingest_base64_frame(make_synthetic_jpeg_b64("checker"), seq=0)
    provider = MockMultimodalProvider(token_delay_s=0.0)

    inp = MultimodalInput(
        utterance_text="What do you see on my camera?",
        visual_frames=buf.get_context_frames(),
        history=[],
    )
    chunks = [c async for c in provider.stream_response(inp)]
    full = "".join(chunks)
    assert "[Demo Mode]" in full
    assert "320x240" in full
    assert len(chunks) > 5


@pytest.mark.asyncio
async def test_mock_tts_streams_valid_pcm16_chunks():
    tts = MockStreamingTtsProvider(chunk_ms=40, chunk_delay_s=0.0)
    chunks = [c async for c in tts.stream_sentence("Hello, streaming audio works smoothly.")]
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c.pcm16_bytes) > 0
        assert len(c.pcm16_bytes) % 2 == 0
        assert c.sample_rate == 16000


def test_incremental_sentence_chunker_flushes_early_clauses():
    chunker = IncrementalSentenceChunker(min_clause_chars=16, max_buffer_chars=48)
    tokens = ["Hello ", "world! ", "This ", "is ", "a ", "test."]
    flushed: list[str] = []
    for tok in tokens:
        flushed.extend(chunker.push(tok))
    tail = chunker.flush()
    if tail:
        flushed.append(tail)
    assert flushed == ["Hello world!", "This is a test."]
