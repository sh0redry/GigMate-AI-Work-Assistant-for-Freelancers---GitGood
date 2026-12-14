"""Model-backed planner and composer for the bounded assistant (ADR 0011, batch 5).

Selected only with ``GIGMATE_ASSISTANT_ENGINE=model`` AND every existing reviewed
model gate (``GIGMATE_LLM_LIVE=1``, ``GIGMATE_LLM_ALLOW_LIVE_ORIGIN=1``, vendor,
model, key file, endpoint checks, operator prices and budget). Otherwise the
offline rule engine answers and ``capabilities`` reports why.

Each paid call runs in a short-lived child process (``python -m
gigmate.assistant_model``) with a hard deadline and no automatic retry, reusing
the extraction provider's endpoint, credential, cost-plan and HTTP code. Inputs
are minimised (owner decision O2): the planner sees only the merchant's question
and which items are selected; the composer sees the bounded consented context
with phone numbers and emails masked. Outputs are only parsed and validated by
the caller; the server still runs every tool and owns every binding.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from gigmate.assistant_plan import AssistantComposition, AssistantPlan

ENGINE_ENV = "GIGMATE_ASSISTANT_ENGINE"
CALL_DEADLINE_SECONDS = 20
CHILD_GRACE_SECONDS = 5
MAX_RESULT_BYTES = 256 * 1024
PROMPTS = Path(__file__).resolve().parent / "assistant_prompts"
PRICE_ENVS = ("GIGMATE_LLM_COST_INPUT_USD_PER_1K", "GIGMATE_LLM_COST_OUTPUT_USD_PER_1K")

_PHONE = re.compile(r"(?<![0-9])[+]?[0-9][0-9 ().-]{6,}[0-9](?![0-9])")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}")


class ModelRefused(Exception):
    """The reviewed seam refused before or after a call (gate, budget, vendor error)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def selected() -> bool:
    return os.environ.get(ENGINE_ENV, "rules").strip().lower() == "model"


def _prompt(stage: str) -> tuple[str, str]:
    """System prompt text (with the generated output schema) and its version."""
    body = (PROMPTS / f"{stage}_v1.txt").read_text(encoding="utf-8")
    first = body.splitlines()[0]
    if not first.startswith("prompt_version: "):
        raise ModelRefused("llm:prompt-malformed")
    schema = AssistantPlan if stage == "planner" else AssistantComposition
    return body + json.dumps(schema.model_json_schema(), ensure_ascii=False), first.split(": ", 1)[
        1
    ]


def unavailable_reason() -> str | None:
    """Stable code explaining why the model engine cannot run, or None when it can."""
    if not selected():
        return "ASSISTANT_MODEL_NOT_SELECTED"
    from gigmate.extraction.llm import LLMProvider, validate_provider_config

    probe = LLMProvider()
    probe._SKELETON_SEAM = False
    refusal = probe._refusal_reason(None)
    if refusal is not None:
        return refusal[0]
    if not probe._allow_live_origin:
        return "llm:live-origin-not-allowed"
    if validate_provider_config():
        return "llm:config-invalid"
    if not all(os.environ.get(name) for name in PRICE_ENVS):
        return "llm:operator-pricing-required"
    try:
        _prompt("planner")
        _prompt("composer")
    except (OSError, ModelRefused):
        return "llm:prompt-malformed"
    return None


def vendor() -> str | None:
    return os.environ.get("GIGMATE_LLM_PROVIDER") or None


def mask(text: str) -> str:
    """Mask phone numbers and emails in customer text before it reaches a vendor."""
    return _EMAIL.sub("[email]", _PHONE.sub("[phone]", text))


def planner_input(request: dict) -> dict:
    return {
        "question": request["question"],
        "today": request["today"],
        "timezone": request["timezone"],
        "default_duration_minutes": request["default_duration_minutes"],
        "selection": request["selection"],
    }


def composer_input(request: dict) -> dict:
    return {
        "kind": request["kind"],
        "language": request["language"],
        "question": request["question"],
        "dictated": request["dictated"],
        "messages": [
            {
                "message_id": m["message_id"],
                "message_revision": m["message_revision"],
                "occurred_at": m["occurred_at"],
                "text": mask(m["text"]),
            }
            for m in request["messages"]
        ],
        "order": (
            {
                "summary": mask(request["order"].get("summary") or ""),
                "status": request["order"].get("status"),
                "field_status": request["order"].get("field_status"),
            }
            if request.get("order")
            else None
        ),
        "free_windows": [
            {"start_at": w["start_at"], "end_at": w["end_at"], "label": w["label"]}
            for w in request.get("free_windows", [])
        ],
    }


def run_child(payload: dict) -> dict:
    """Issue one paid call in a child process; a deadline means an unknown outcome."""
    completed = subprocess.run(
        [sys.executable, "-m", "gigmate.assistant_model"],
        input=json.dumps(payload, ensure_ascii=False).encode(),
        capture_output=True,
        timeout=CALL_DEADLINE_SECONDS + CHILD_GRACE_SECONDS,
        check=False,
    )
    if completed.returncode != 0 or len(completed.stdout) > MAX_RESULT_BYTES:
        raise RuntimeError("assistant model child failed")
    result = json.loads(completed.stdout)
    if result.get("request_id") != payload["request_id"]:
        raise RuntimeError("assistant model child returned another request")
    return result


class ModelEngine:
    """Planner and composer backed by the reviewed model seam."""

    engine = "model"

    def __init__(self, runner=run_child):
        self._run = runner
        self.model_calls: list[dict] = []

    def _call(self, stage: str, user: dict) -> str:
        system, version = _prompt(stage)
        request_id = uuid4().hex
        began = time.monotonic()
        result = self._run(
            {
                "stage": stage,
                "system": system,
                "user": json.dumps(user, ensure_ascii=False),
                "request_id": request_id,
            }
        )
        # Trace without content: stage, versions, correlation, tokens and cost only.
        self.model_calls.append(
            {
                "stage": stage,
                "prompt_version": version,
                "model": result.get("model"),
                "request_id": request_id,
                "latency_ms": int((time.monotonic() - began) * 1000),
                "input_tokens": result.get("input_tokens"),
                "output_tokens": result.get("output_tokens"),
                "cost_usd": result.get("cost_usd"),
                "note": result.get("note"),
            }
        )
        if result.get("refused"):
            raise ModelRefused(result["refused"])
        raw = result.get("raw")
        if not isinstance(raw, str):
            raise ModelRefused("llm:response-malformed")
        return raw

    def plan(self, request: dict) -> str:
        return self._call("planner", planner_input(request))

    def compose(self, request: dict) -> str:
        from gigmate.assistant import ComposerUnavailable

        if request["kind"] == "reply_draft" and not (
            request["selected_sources"] or request["messages"]
        ):
            raise ComposerUnavailable("ASSISTANT_NO_SOURCE")
        return self._call("composer", composer_input(request))


def main() -> int:
    """Child process: exactly one bounded chat completion, never retried."""
    import httpx

    from gigmate import secrets
    from gigmate.extraction import llm

    llm._MAX_RETRIES = 0
    raw = sys.stdin.buffer.read(MAX_RESULT_BYTES + 1)
    if len(raw) > MAX_RESULT_BYTES:
        return 2
    payload = json.loads(raw)
    request_id = payload["request_id"]

    class _Call(llm.LLMProvider):
        _SKELETON_SEAM = False

        def _render_user_message(self, request):
            return payload["user"]

    call = _Call()
    out = {"request_id": request_id, "model": call._model_version()}

    def emit(**values):
        sys.stdout.buffer.write(json.dumps({**out, **values}, ensure_ascii=False).encode())
        return 0

    refusal = call._refusal_reason(None)
    if refusal is not None:
        return emit(refused=refusal[0])
    if not call._allow_live_origin:
        return emit(refused="llm:live-origin-not-allowed")
    note, max_tokens = call._cost_plan(payload["system"], None)
    if note is not None:
        return emit(refused=note)
    try:
        text, usage = call._call_chat_completion(
            endpoint=call._resolved_endpoint(),
            api_key=secrets.secret(llm._API_KEY_ENV) or "",
            model=call._configured_model or "",
            prompt_body=payload["system"],
            request=None,
            request_id=request_id,
            began=llm._now(),
            max_tokens=max_tokens,
        )
    except llm._TotalDeadlineExceeded:
        return 4  # the request may have been processed: unknown, never retried
    except httpx.HTTPError as error:
        return emit(refused=llm._stable_http_code(error))
    except (json.JSONDecodeError, llm._MalformedVendorResponse, KeyError, IndexError):
        return emit(refused="llm:response-malformed")
    cost, cost_note, input_tokens, output_tokens = call._evaluate_cost(usage)
    usage_out = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": str(cost) if isinstance(cost, Decimal) else None,
        "note": cost_note,
    }
    if cost is not None and llm._cost_budget_problem(cost) is not None:
        return emit(refused="llm:cost-budget-exceeded", **usage_out)
    return emit(raw=text, **usage_out)


if __name__ == "__main__":
    raise SystemExit(main())
