"""Tests for barge-in cancellation and stale audio chunk purging."""

import asyncio
import pytest

from app.interruption.manager import InterruptionManager


@pytest.mark.asyncio
async def test_interruption_cancels_task_and_purges_stale_queue_items():
    mgr = InterruptionManager()
    outbound: asyncio.Queue[tuple[str | None, dict]] = asyncio.Queue()

    gen_1 = mgr.next_generation_id()

    async def slow_generation() -> None:
        await asyncio.sleep(10.0)

    task = asyncio.create_task(slow_generation())
    mgr.register_task(gen_1, task)

    await outbound.put((gen_1, {"type": "assistant.audio_chunk", "seq": 0}))
    await outbound.put((gen_1, {"type": "assistant.audio_chunk", "seq": 1}))
    await outbound.put((None, {"type": "metrics.update"}))

    result = await mgr.cancel_active(reason="test_barge_in", outbound_queue=outbound)
    assert result.cancelled_generation_id == gen_1
    assert result.discarded_chunks == 2
    assert result.barge_in_latency_ms < 150.0
    assert not mgr.is_current(gen_1)
    assert task.cancelled() or task.done()

    # Non-generation event should remain preserved in outbound queue
    assert outbound.qsize() == 1
    rem_gen, rem_payload = await outbound.get()
    assert rem_gen is None
    assert rem_payload["type"] == "metrics.update"
