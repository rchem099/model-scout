"""API checks that need no network: k limits, /pipeline/run token, n8n relay logging."""

import json

import pytest
from fastapi.testclient import TestClient

import rag.api as api
import rag.llm as llm


@pytest.fixture
def client():
    return TestClient(api.app)


@pytest.mark.parametrize("k", [0, 11])
def test_ask_rejects_k_out_of_range(client, k):
    assert client.post("/ask", json={"question": "hi", "k": k}).status_code == 422


def test_pipeline_run_disabled_without_token_in_env(client, monkeypatch):
    monkeypatch.delenv("PIPELINE_TOKEN", raising=False)
    assert client.post("/pipeline/run").status_code == 503


def test_pipeline_run_rejects_missing_or_wrong_token(client, monkeypatch):
    monkeypatch.setenv("PIPELINE_TOKEN", "right")
    assert client.post("/pipeline/run").status_code == 401
    assert client.post("/pipeline/run", headers={"X-Token": "wrong"}).status_code == 401


def test_pipeline_run_accepts_right_token(client, monkeypatch):
    monkeypatch.setenv("PIPELINE_TOKEN", "right")
    monkeypatch.setattr(api, "run_and_diff", lambda: {"ok": True, "changes": []})
    assert client.post("/pipeline/run", headers={"X-Token": "right"}).json() == {"ok": True, "changes": []}


class FakeAnthropicResponse:
    ok, status_code, headers = True, 200, {"content-type": "application/json"}

    def json(self):
        return {"model": "claude-haiku-5-5", "content": [{"type": "text", "text": "hi"}],
                "usage": {"input_tokens": 1000, "output_tokens": 200}}


def test_relay_logs_n8n_calls(client, monkeypatch, tmp_path):
    log = tmp_path / "llm_calls.jsonl"
    monkeypatch.setattr(llm, "LOG", log)
    monkeypatch.setattr(api.requests, "post", lambda *a, **kw: FakeAnthropicResponse())

    r = client.post("/v1/messages", headers={"x-api-key": "n8n-key"},
                    json={"model": "claude-haiku-5-5", "max_tokens": 10, "messages": []})

    assert r.json()["content"][0]["text"] == "hi"
    entry = json.loads(log.read_text())
    assert entry["source"] == "n8n"
    assert (entry["input_tokens"], entry["output_tokens"]) == (1000, 200)
    # Haiku in our table: $0.10 in / $0.50 out per 1M tokens
    assert entry["cost_usd"] == pytest.approx((1000 * 0.1 + 200 * 0.5) / 1e6)
