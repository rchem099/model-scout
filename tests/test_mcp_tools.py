"""Tests on a small FAKE table (invented numbers), so they don't depend on real data."""

import importlib

import pandas as pd
import pytest

FAKE = pd.DataFrame([
    # model_id, name, provider, iq, in, out, tps, ttft, ctx, inputs, open, fetched
    ["big", "Big", "A", 70, 3.0, 15.0, 50, 1.0, 200000, ["text", "image", "pdf"], False, "2026-12-07"],
    ["small", "Small", "A", 40, 0.1, 0.4, 200, 0.3, 128000, ["text"], False, "2026-12-07"],
    ["open", "Open", "B", 55, 0.5, 2.0, 80, 0.8, 128000, ["text"], True, "2026-12-07"],
], columns=["model_id", "name", "provider", "intelligence_index", "price_input_per_1m",
            "price_output_per_1m", "output_tokens_per_second", "time_to_first_token_s",
            "context_window", "input_types", "open_weights", "aa_fetched_at"])


@pytest.fixture
def server(tmp_path, monkeypatch):
    path = tmp_path / "models.parquet"
    FAKE.to_parquet(path)
    monkeypatch.setenv("MODEL_SCOUT_TABLE", str(path))
    import mcp_server.server as s
    return importlib.reload(s)  # reload so it picks up the fake table path


def test_list_filters_by_input_type(server):
    assert [m["model_id"] for m in server.list_models(input_type="pdf")] == ["big"]


def test_compare_rejects_unknown_id(server):
    assert "error" in server.compare_models(["big", "nope"])


def test_cheap_use_case_prefers_cheap_model(server):
    assert server.recommend_model("high_volume_cheap")["recommendations"][0]["model_id"] == "small"


def test_reasoning_use_case_prefers_smart_model(server):
    assert server.recommend_model("complex_reasoning")["recommendations"][0]["model_id"] == "big"


def test_chat_does_not_pick_a_model_slow_to_start(tmp_path, monkeypatch):
    # "slowstart" writes fastest and is cheapest, but waits 180 s before its first token:
    # for a chat it must not come first.
    table = pd.DataFrame([
        ["slowstart", "Slow start", "A", 40, 0.1, 0.4, 300, 180.0, 128000, ["text"], False, "2026-12-07"],
        ["snappy", "Snappy", "B", 40, 0.2, 0.8, 120, 0.5, 128000, ["text"], False, "2026-12-07"],
    ], columns=FAKE.columns)
    path = tmp_path / "models.parquet"
    table.to_parquet(path)
    monkeypatch.setenv("MODEL_SCOUT_TABLE", str(path))
    import mcp_server.server as s
    s = importlib.reload(s)
    assert s.recommend_model("low_latency_chat")["recommendations"][0]["model_id"] == "snappy"


def test_open_weights_filter(server):
    recs = server.recommend_model("complex_reasoning", must_be_open_weights=True)["recommendations"]
    assert [r["model_id"] for r in recs] == ["open"]
