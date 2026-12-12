"""Tests for dynamic video frame deduplication and bounded visual context buffer."""

import time

from app.video.selector import DynamicVisualBuffer
from tests.conftest import make_synthetic_jpeg_b64


def test_duplicate_frames_are_discarded():
    buf = DynamicVisualBuffer(
        target_width=320,
        target_height=240,
        max_buffer_frames=4,
        hash_distance_threshold=6,
        min_sample_interval_ms=50,
    )
    frame_a = make_synthetic_jpeg_b64("gradient")

    res1 = buf.ingest_base64_frame(frame_a, seq=0)
    assert res1.selected is True
    assert res1.reason == "initial_frame"

    time.sleep(0.06)
    res2 = buf.ingest_base64_frame(frame_a, seq=1)
    assert res2.selected is False
    assert res2.reason == "duplicate_frame"
    assert buf.frames_received == 2
    assert buf.frames_selected == 1
    assert buf.frames_discarded == 1
    assert buf.retention_ratio == 0.5


def test_scene_change_triggers_selection_and_respects_buffer_limit():
    buf = DynamicVisualBuffer(
        target_width=320,
        target_height=240,
        max_buffer_frames=2,
        hash_distance_threshold=6,
        min_sample_interval_ms=10,
    )
    patterns = ["gradient", "checker", "stripes", "gradient", "checker"]
    for idx, pat in enumerate(patterns):
        time.sleep(0.02)
        res = buf.ingest_base64_frame(make_synthetic_jpeg_b64(pat), seq=idx)
        assert res.selected is True

    assert buf.buffer_size == 2
    context = buf.get_context_frames(max_frames=3)
    assert len(context) == 2
    assert [f.seq for f in context] == [3, 4]
