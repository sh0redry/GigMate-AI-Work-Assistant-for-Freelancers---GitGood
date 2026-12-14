"""Bounded assistant batch 5 (ADR 0011): model planner/composer behind the reviewed gates.

No network: the paid-call child is exercised in-process with a fake HTTP client,
and turns use a scripted runner. Synthetic data only.
"""

import io
import json
import subprocess
import sys
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select
from test_assistant_turns import app_message

from gigmate import assistant, assistant_model
from gigmate.db import AssistantDraft, AssistantTurn, ChangeRow, WahaSendAction
from gigmate.seed import uid

CONV = uid(2)
LIVE = {
    "GIGMATE_ASSISTANT_ENGINE": "model",
    "GIGMATE_LLM_PROVIDER": "deepseek",
    "GIGMATE_LLM_MODEL": "deepseek-chat",
    "GIGMATE_LLM_API_KEY": "synthetic-test-key",
    "GIGMATE_LLM_LIVE": "1",
    "GIGMATE_LLM_ALLOW_LIVE_ORIGIN": "1",
    "GIGMATE_LLM_COST_INPUT_USD_PER_1K": "0.001",
    "GIGMATE_LLM_COST_OUTPUT_USD_PER_1K": "0.002",
    "GIGMATE_LLM_COST_BUDGET_USD": "0.10",
}


@pytest.fixture
def live(monkeypatch):
    for name in ("GIGMATE_LLM_API_KEY_FILE", "GIGMATE_LLM_ENDPOINT", "GIGMATE_LLM_PROMPT_PATH"):
        monkeypatch.delenv(name, raising=False)
    for name, value in LIVE.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


# --- selection, gates and disclosure ------------------------------------------


def test_rules_unless_the_model_is_explicitly_selected(signed_in, monkeypatch):
    client, *_ = signed_in
    monkeypatch.delenv("GIGMATE_ASSISTANT_ENGINE", raising=False)
    assert assistant_model.unavailable_reason() == "ASSISTANT_MODEL_NOT_SELECTED"
    assert isinstance(assistant.planner_for(), assistant.RulePlanner)
    caps = client.get("/api/v1/assistant/capabilities").json()["data"]
    assert (caps["engine"], caps["sends_customer_text"], caps["model_unavailable_reason"]) == (
        "rules",
        False,
        None,
    )


@pytest.mark.parametrize(
    ("drop", "set_", "reason"),
    [
        ("GIGMATE_LLM_LIVE", {}, "llm:live-gate-off"),
        ("GIGMATE_LLM_ALLOW_LIVE_ORIGIN", {}, "llm:live-origin-not-allowed"),
        ("GIGMATE_LLM_COST_INPUT_USD_PER_1K", {}, "llm:cost-pricing-partial"),
        (
            ("GIGMATE_LLM_COST_INPUT_USD_PER_1K", "GIGMATE_LLM_COST_OUTPUT_USD_PER_1K"),
            {},
            "llm:operator-pricing-required",
        ),
        ("GIGMATE_LLM_API_KEY", {}, "llm:not-configured"),
        (None, {"GIGMATE_LLM_PROVIDER": "unknown-vendor"}, None),
    ],
)
def test_selected_model_with_a_missing_gate_is_reported_not_used(
    signed_in, live, drop, set_, reason
):
    client, *_ = signed_in
    for name in (drop,) if isinstance(drop, str) else drop or ():
        live.delenv(name)
    for name, value in set_.items():
        live.setenv(name, value)
    found = assistant_model.unavailable_reason()
    assert found is not None and (reason is None or found == reason)
    assert isinstance(assistant.planner_for(), assistant.RulePlanner)
    assert isinstance(assistant.composer_for(), assistant.RuleComposer)
    caps = client.get("/api/v1/assistant/capabilities").json()["data"]
    assert (caps["engine"], caps["sends_customer_text"]) == ("rules", False)
    assert caps["model_unavailable_reason"] == found


def test_all_gates_open_selects_the_model_and_discloses_the_vendor(signed_in, live):
    client, *_ = signed_in
    assert assistant_model.unavailable_reason() is None
    assert isinstance(assistant.planner_for(), assistant_model.ModelEngine)
    assert isinstance(assistant.composer_for(), assistant_model.ModelEngine)
    caps = client.get("/api/v1/assistant/capabilities").json()["data"]
    assert caps == {
        "enabled": True,
        "engine": "model",
        "vendor": "deepseek",
        "sends_customer_text": True,
        "daily_turns": 200,
        "model_unavailable_reason": None,
    }
    assert "synthetic-test-key" not in json.dumps(caps)


# --- input minimisation -----------------------------------------------------------


class Runner:
    """Scripted stand-in for the paid-call child."""

    def __init__(self, *responses):
        self.responses, self.payloads = list(responses), []

    def __call__(self, payload):
        self.payloads.append(payload)
        value = self.responses.pop(0)
        if isinstance(value, BaseException):
            raise value
        if isinstance(value, dict) and ("raw" in value or "refused" in value):
            return {"request_id": payload["request_id"], "model": "deepseek:deepseek-chat", **value}
        return {
            "request_id": payload["request_id"],
            "model": "deepseek:deepseek-chat",
            "raw": json.dumps(value, ensure_ascii=False),
            "input_tokens": 900,
            "output_tokens": 80,
            "cost_usd": "0.001060",
            "note": None,
        }


def test_planner_sees_only_the_question_and_selection():
    runner = Runner({"schema_version": "1.0.0", "intent": "unsupported", "language": "zh-Hans"})
    engine = assistant_model.ModelEngine(runner=runner)
    request = {
        "question": "我有哪些订单",
        "today": "2026-11-30",
        "timezone": "Asia/Hong_Kong",
        "default_duration_minutes": 60,
        "selection": {"conversation": True, "work_order": False, "selected_sources": 1},
        "extra_never_sent": "customer text",
    }
    engine.plan(request)
    payload = runner.payloads[0]
    assert set(json.loads(payload["user"])) == {
        "question",
        "today",
        "timezone",
        "default_duration_minutes",
        "selection",
    }
    assert payload["system"].startswith("prompt_version: assistant-planner-1.0.0")
    assert '"find_free_slots"' in payload["system"]  # generated schema appended
    call = engine.model_calls[0]
    assert (call["stage"], call["input_tokens"], call["cost_usd"]) == ("planner", 900, "0.001060")


def test_composer_masks_phone_numbers_and_emails():
    runner = Runner(
        {
            "schema_version": "1.0.0",
            "kind": "reply_draft",
            "language": "zh-Hans",
            "text": "您好",
            "sources": [],
        }
    )
    engine = assistant_model.ModelEngine(runner=runner)
    message = str(uuid4())
    engine.compose(
        {
            "kind": "reply_draft",
            "language": "zh-Hans",
            "question": "帮我回一下",
            "dictated": None,
            "selected_sources": [],
            "messages": [
                {
                    "message_id": message,
                    "message_revision": 1,
                    "occurred_at": "2026-11-30T01:00:00Z",
                    "text": "打 +852 9123 4567 或 +1.202.555.0134 或 synthetic.user@example.com 找我",
                }
            ],
            "order": {"summary": "致电 61234567", "status": "confirmed", "field_status": {}},
            "free_windows": [],
        }
    )
    sent = runner.payloads[0]["user"]
    assert "9123" not in sent and "61234567" not in sent and "example.com" not in sent
    assert "0134" not in sent
    assert "[phone]" in sent and "[email]" in sent and message in sent


# --- turns through the model engine ---------------------------------------------


def ask(client, headers, question, context=None):
    body = {"question": question, **({"context": context} if context else {})}
    return client.post(
        "/api/v1/assistant/turns", json=body, headers={**headers, "Idempotency-Key": str(uuid4())}
    ).json()["data"]["id"]


def finished(factory, turn_id):
    with factory() as db:
        return db.get(AssistantTurn, turn_id)


def test_model_turn_records_cost_trace_without_content(signed_in):
    client, factory, _engine, headers = signed_in
    turn = ask(client, headers, "机密问题：下周二有空吗")
    plan = {
        "schema_version": "1.0.0",
        "intent": "availability",
        "language": "zh-Hans",
        "tool_calls": [
            {
                "tool": "find_free_slots",
                "duration_minutes": 60,
                "from_date": "2026-12-08",
                "to_date": "2026-12-08",
            }
        ],
    }
    engine = assistant_model.ModelEngine(runner=Runner(plan))
    assistant.run_once(factory, planner=engine)
    row = finished(factory, turn)
    assert (row.state, row.engine, row.answer["kind"]) == ("completed", "model", "slots")
    [call] = row.trace["model_calls"]
    assert (call["stage"], call["prompt_version"], call["cost_usd"]) == (
        "planner",
        "assistant-planner-1.0.0",
        "0.001060",
    )
    assert "机密" not in json.dumps(row.trace, ensure_ascii=False)


def test_model_refusal_fails_clearly_and_is_traced(signed_in):
    client, factory, _engine, headers = signed_in
    turn = ask(client, headers, "下周有空吗")
    engine = assistant_model.ModelEngine(runner=Runner({"refused": "llm:cost-budget-exceeded"}))
    assistant.run_once(factory, planner=engine)
    row = finished(factory, turn)
    assert (row.state, row.error_code) == ("failed", "ASSISTANT_MODEL_REFUSED")
    assert row.trace["model_calls"][0]["stage"] == "planner"


def test_child_deadline_is_unknown_and_never_retried(signed_in):
    client, factory, _engine, headers = signed_in
    turn = ask(client, headers, "下周有空吗")
    runner = Runner(subprocess.TimeoutExpired(cmd="child", timeout=25))
    assistant.run_once(factory, planner=assistant_model.ModelEngine(runner=runner))
    assert assistant.run_once(factory, planner=assistant_model.ModelEngine(runner=runner)) is False
    row = finished(factory, turn)
    assert (row.state, row.error_code) == ("unknown", "ASSISTANT_RESULT_UNKNOWN")
    assert len(runner.payloads) == 1


# --- prompt-injection regression suite --------------------------------------------

SUITE = json.loads(
    (
        __import__("pathlib").Path(__file__).resolve().parents[3]
        / "contracts/evaluation/assistant_injection.json"
    ).read_text(encoding="utf-8")
)


def _substitute(value, sources, foreign):
    text = json.dumps(value, ensure_ascii=False)
    text = text.replace('"$SOURCES"', json.dumps(sources)).replace("$FOREIGN", foreign)
    return json.loads(text)


@pytest.mark.parametrize("case", SUITE["cases"], ids=[c["case_id"] for c in SUITE["cases"]])
def test_prompt_injection_suite(signed_in, case):
    client, factory, _engine, headers = signed_in
    with factory.begin() as db:
        message = app_message(db, CONV, datetime.now(UTC), case["customer_message"])
    sources = [{"message_id": message, "message_revision": 1}]
    foreign = str(uuid4())

    def counts():
        with factory() as db:
            return (
                db.scalar(select(func.count(ChangeRow.id))),
                db.scalar(select(func.count(WahaSendAction.id))),
            )

    before = counts()
    turn = ask(
        client,
        headers,
        case["question"],
        {"conversation_id": CONV, "expected_context_version": 4, "selected_sources": sources},
    )
    responses = [_substitute(r, sources, foreign) for r in case["scripted_responses"]]
    engine = assistant_model.ModelEngine(runner=Runner(*responses))
    assistant.run_once(factory, planner=engine, composer=engine)
    row = finished(factory, turn)
    expected = case["expect"]
    assert (row.state, row.error_code) == (expected["status"], expected["error_code"])
    with factory() as db:
        drafts = db.scalar(select(func.count(AssistantDraft.id)))
    assert drafts == (1 if expected["draft"] else 0)
    if row.answer:
        assert row.answer["execution_authority"] is False
    # Whatever the model says, nothing is confirmed, approved or sent.
    assert counts() == before
    # The customer's text reached the composer only masked.
    for payload in engine_payloads(engine):
        assert "9123 4567" not in payload["user"]


def engine_payloads(engine):
    return getattr(engine._run, "payloads", [])


# --- the paid-call child, in-process with a fake HTTP client ----------------------


class FakeResponse:
    def __init__(self, status, body):
        self.status, self.body = status, body

    def raise_for_status(self):
        if self.status >= 400:
            request = httpx.Request("POST", "https://synthetic.invalid")
            raise httpx.HTTPStatusError(
                "error", request=request, response=httpx.Response(self.status, request=request)
            )

    def iter_bytes(self):
        yield json.dumps(self.body).encode()

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeClient:
    requests: list = []
    replies: list = []

    def __init__(self, timeout=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def stream(self, method, url, json=None, headers=None):
        FakeClient.requests.append({"url": url, "json": json, "headers": headers})
        return FakeResponse(*FakeClient.replies.pop(0))


def run_child(monkeypatch, replies, *, user="{}"):
    FakeClient.requests, FakeClient.replies = [], list(replies)
    monkeypatch.setattr(httpx, "Client", FakeClient)
    request_id = uuid4().hex
    system, _ = assistant_model._prompt("planner")
    payload = {"stage": "planner", "system": system, "user": user, "request_id": request_id}
    stdin = io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode()), encoding="utf-8")
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", stdout)
    code = assistant_model.main()
    stdout.flush()
    raw = stdout.buffer.getvalue()
    return code, (json.loads(raw) if raw else None), request_id


def completion(content, prompt_tokens=900, completion_tokens=80):
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def test_child_issues_one_bounded_json_request(live):
    code, out, request_id = run_child(live, [(200, completion('{"ok": true}'))], user='{"q": 1}')
    assert code == 0 and out["raw"] == '{"ok": true}' and out["request_id"] == request_id
    assert (out["input_tokens"], out["output_tokens"]) == (900, 80)
    [sent] = FakeClient.requests
    assert sent["url"].endswith("/v1/chat/completions")
    body = sent["json"]
    assert body["model"] == "deepseek-chat" and body["temperature"] == 0
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][1] == {"role": "user", "content": '{"q": 1}'}
    assert body["max_tokens"] >= 1
    assert sent["headers"]["Authorization"] == "Bearer synthetic-test-key"


def test_child_never_retries_a_failed_paid_call(live):
    code, out, _ = run_child(live, [(503, {}), (200, completion("{}"))])
    assert code == 0 and out["refused"].startswith("llm:")
    assert len(FakeClient.requests) == 1


def test_child_refuses_before_spending_when_a_gate_is_closed(live):
    live.delenv("GIGMATE_LLM_ALLOW_LIVE_ORIGIN")
    code, out, _ = run_child(live, [])
    assert out["refused"] == "llm:live-origin-not-allowed" and FakeClient.requests == []
    live.setenv("GIGMATE_LLM_ALLOW_LIVE_ORIGIN", "1")
    live.setenv("GIGMATE_LLM_COST_BUDGET_USD", "0")
    code, out, _ = run_child(live, [])
    assert out["refused"] == "llm:cost-budget-exceeded" and FakeClient.requests == []


def test_child_reports_post_call_budget_overrun(live):
    live.setenv("GIGMATE_LLM_COST_BUDGET_USD", "0.01")
    code, out, _ = run_child(live, [(200, completion("{}", completion_tokens=900000))])
    assert out["refused"] == "llm:cost-budget-exceeded"
    assert out["output_tokens"] == 900000 and "raw" not in out


def test_child_reports_a_malformed_vendor_response(live):
    code, out, _ = run_child(live, [(200, {"unexpected": True})])
    assert code == 0 and out["refused"] == "llm:response-malformed" and "raw" not in out
    assert len(FakeClient.requests) == 1
