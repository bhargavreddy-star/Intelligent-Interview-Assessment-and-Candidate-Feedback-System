"""Reusable local Ollama HTTP client for the AI Interview Assistant backend."""

from __future__ import annotations

import contextlib
import contextvars
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from dotenv import load_dotenv

load_dotenv()

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "ai-interview-assistant"
DEFAULT_OLLAMA_TIMEOUT_SECONDS = 120.0

TASK_TIMEOUT_DEFAULTS: dict[str, float] = {
    "interview_start": 120.0,
    "interview_next": 120.0,
    "interview_eval": 180.0,
    "assessment_generate": 360.0,
    "topic_content": 240.0,
    "topic_weak_areas": 180.0,
    "course_generate": 900.0,
}

_LAST_META_VAR: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar(
    "ollama_last_response_meta",
    default={},
)


def get_task_timeout(task_name: str) -> float:
    """Return configurable request timeout in seconds for a specific AI task."""
    env_key = f"OLLAMA_TIMEOUT_{task_name.upper()}"
    raw_override = (os.getenv(env_key) or "").strip()
    if raw_override:
        try:
            parsed = float(raw_override)
            if parsed > 0:
                return parsed
        except ValueError:
            pass
    return TASK_TIMEOUT_DEFAULTS.get(task_name, DEFAULT_OLLAMA_TIMEOUT_SECONDS)


def get_last_response_meta() -> dict[str, Any]:
    """Return context-isolated metadata from the most recent Ollama /api/chat response."""
    return dict(_LAST_META_VAR.get())


PRIORITY_INTERACTIVE = 0
PRIORITY_BACKGROUND = 1

DEFAULT_RUNTIME_COOLDOWN_SECONDS = 45.0
MAX_RUNTIME_COOLDOWN_SECONDS = 120.0

_COOLDOWN_LOCK = threading.Lock()
_COOLDOWN_UNTIL: float = 0.0
_COOLDOWN_REASON: str | None = None
_CONSECUTIVE_RUNTIME_FAILURES: int = 0


def classify_ollama_runtime_error(message: str | None) -> str | None:
    """Classify runtime/GPU/connectivity failures from an Ollama error string."""
    if not message:
        return None
    lowered = message.lower()
    if any(
        marker in lowered
        for marker in (
            "cuda error",
            "shared object initialization failed",
            "cublas",
            "cufft",
            "cusparse",
        )
    ):
        return "cuda_error"
    if any(
        marker in lowered
        for marker in (
            "out of memory",
            "failed to allocate",
            "not enough memory",
        )
    ):
        return "oom_error"
    if any(
        marker in lowered
        for marker in (
            "llama-server",
            "process has terminated",
            "exit status 0x",
            "runner process",
            "signal: killed",
        )
    ):
        return "llama_server_terminated"
    if "ollama http 5" in lowered:
        return "http_500"
    if any(
        marker in lowered
        for marker in (
            "unable to connect to ollama",
            "connection refused",
            "ollama busy; request timed out waiting for gpu slot",
        )
    ):
        return "ollama_unavailable"
    return None


def is_ollama_runtime_failure(message: str | None) -> bool:
    """Return True when an error reflects Ollama runtime/GPU/connectivity failure."""
    return classify_ollama_runtime_error(message) is not None


def _get_runtime_cooldown_base() -> float:
    raw = (os.getenv("OLLAMA_RUNTIME_COOLDOWN_SECONDS") or "").strip()
    if raw:
        try:
            val = float(raw)
            return max(0.0, val)
        except ValueError:
            pass
    return DEFAULT_RUNTIME_COOLDOWN_SECONDS


def _enter_runtime_cooldown(reason: str) -> float:
    global _COOLDOWN_UNTIL, _COOLDOWN_REASON, _CONSECUTIVE_RUNTIME_FAILURES
    base = _get_runtime_cooldown_base()
    if base <= 0:
        return 0.0
    with _COOLDOWN_LOCK:
        _CONSECUTIVE_RUNTIME_FAILURES += 1
        exponent = min(_CONSECUTIVE_RUNTIME_FAILURES - 1, 2)
        duration = min(MAX_RUNTIME_COOLDOWN_SECONDS, base * (2 ** exponent))
        _COOLDOWN_UNTIL = time.monotonic() + duration
        _COOLDOWN_REASON = reason
        return duration


def _clear_runtime_cooldown() -> None:
    global _COOLDOWN_UNTIL, _COOLDOWN_REASON, _CONSECUTIVE_RUNTIME_FAILURES
    with _COOLDOWN_LOCK:
        _COOLDOWN_UNTIL = 0.0
        _COOLDOWN_REASON = None
        _CONSECUTIVE_RUNTIME_FAILURES = 0


def reset_ollama_cooldown() -> None:
    """Explicitly clear runtime failure cooldown state (primarily for tests/recovery)."""
    _clear_runtime_cooldown()


def get_ollama_cooldown_status() -> dict[str, Any]:
    """Return current bounded runtime failure cooldown state."""
    with _COOLDOWN_LOCK:
        remaining = max(0.0, _COOLDOWN_UNTIL - time.monotonic())
        active = remaining > 0
        return {
            "active": active,
            "remaining_seconds": round(remaining, 2),
            "reason": _COOLDOWN_REASON if active else None,
            "consecutive_failures": _CONSECUTIVE_RUNTIME_FAILURES if active else 0,
        }


class _OllamaPriorityGate:
    """Serialize local Ollama GPU calls while prioritizing interactive tasks."""

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._in_flight = False
        self._interactive_waiting = 0
        self._interactive_sessions = 0

    @contextlib.contextmanager
    def interactive_session(self):
        with self._cond:
            self._interactive_sessions += 1
            self._cond.notify_all()
        try:
            yield
        finally:
            with self._cond:
                self._interactive_sessions = max(0, self._interactive_sessions - 1)
                self._cond.notify_all()

    def has_interactive_demand(self) -> bool:
        with self._cond:
            return self._interactive_waiting > 0 or self._interactive_sessions > 0

    def wait_for_interactive_idle(self, timeout: float = 30.0) -> bool:
        deadline = time.monotonic() + max(0.0, timeout)
        with self._cond:
            while self._in_flight or self._interactive_waiting > 0 or self._interactive_sessions > 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._cond.wait(timeout=remaining)
            return True

    def acquire(self, priority: int, timeout: float) -> bool:
        deadline = time.monotonic() + max(0.0, timeout)
        with self._cond:
            if priority == PRIORITY_INTERACTIVE:
                self._interactive_waiting += 1
            try:
                while True:
                    can_run = not self._in_flight and (
                        priority == PRIORITY_INTERACTIVE
                        or (self._interactive_waiting == 0 and self._interactive_sessions == 0)
                    )
                    if can_run:
                        self._in_flight = True
                        return True
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    self._cond.wait(timeout=remaining)
            finally:
                if priority == PRIORITY_INTERACTIVE:
                    self._interactive_waiting = max(0, self._interactive_waiting - 1)
                    self._cond.notify_all()

    def release(self) -> None:
        with self._cond:
            self._in_flight = False
            self._cond.notify_all()


_OLLAMA_GATE = _OllamaPriorityGate()


def interactive_ollama_session():
    """Context manager marking an active multi-step interactive AI workflow."""
    return _OLLAMA_GATE.interactive_session()


def has_interactive_ollama_demand() -> bool:
    """Return True when any interactive assessment/interview request is active or queued."""
    return _OLLAMA_GATE.has_interactive_demand()


def wait_for_interactive_ollama_idle(timeout: float = 30.0) -> bool:
    """Wait until active or waiting interactive Ollama work finishes (bounded by timeout)."""
    return _OLLAMA_GATE.wait_for_interactive_idle(timeout=timeout)


def _record_meta(meta: dict[str, Any], metadata_out: dict[str, Any] | None) -> None:
    _LAST_META_VAR.set(meta)
    if metadata_out is not None:
        metadata_out.clear()
        metadata_out.update(meta)


def get_ollama_config() -> tuple[str, str, float]:
    """Return configured (base_url, model, timeout_seconds) from environment variables."""
    base_url = (os.getenv("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_BASE_URL).strip().rstrip("/")
    model = (os.getenv("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL).strip()
    raw_timeout = (os.getenv("OLLAMA_TIMEOUT_SECONDS") or "").strip()
    try:
        timeout = float(raw_timeout) if raw_timeout else DEFAULT_OLLAMA_TIMEOUT_SECONDS
        if timeout <= 0:
            timeout = DEFAULT_OLLAMA_TIMEOUT_SECONDS
    except ValueError:
        timeout = DEFAULT_OLLAMA_TIMEOUT_SECONDS
    return base_url, model, timeout


def _extract_http_error(exc: urllib.error.HTTPError) -> str:
    """Extract a concise error message from an Ollama HTTP error response."""
    try:
        raw_body = exc.read().decode("utf-8", errors="replace").strip()
    except Exception:
        return exc.reason or str(exc)

    if not raw_body:
        return exc.reason or str(exc)

    try:
        parsed = json.loads(raw_body)
        if isinstance(parsed, dict) and parsed.get("error"):
            return str(parsed["error"])
    except json.JSONDecodeError:
        pass
    return raw_body[:300]


def generate_chat_response(
    prompt: str,
    *,
    temperature: float = 0.4,
    max_tokens: int = 5000,
    num_ctx: int | None = None,
    top_p: float | None = None,
    response_format: str | dict[str, Any] | None = None,
    timeout: float | None = None,
    metadata_out: dict[str, Any] | None = None,
    priority: int = PRIORITY_INTERACTIVE,
) -> str:
    """Call Ollama /api/chat and return generated text or an 'AI Error: ...' string."""
    if not isinstance(prompt, str) or not prompt.strip():
        _record_meta({"done_reason": "empty_prompt", "elapsed_seconds": 0.0}, metadata_out)
        return "AI Error: Empty prompt"

    base_url, model, env_timeout = get_ollama_config()
    effective_timeout = env_timeout if timeout is None else timeout

    cooldown = get_ollama_cooldown_status()
    if cooldown["active"]:
        c_reason = cooldown["reason"]
        # Skip immediately during GPU crash cooldowns, or for any background task while offline/cooling down.
        if priority == PRIORITY_BACKGROUND or c_reason in (
            "cuda_error",
            "oom_error",
            "llama_server_terminated",
            "http_500",
        ):
            _record_meta(
                {
                    "model": model,
                    "elapsed_seconds": 0.0,
                    "done_reason": "runtime_cooldown",
                    "cooldown_reason": c_reason,
                },
                metadata_out,
            )
            return (
                f"AI Error: Ollama runtime in cooldown ({c_reason}); "
                f"retry after {cooldown['remaining_seconds']:.1f}s"
            )

    options: dict[str, Any] = {
        "temperature": temperature,
        "num_predict": max_tokens,
    }
    if num_ctx is not None:
        options["num_ctx"] = num_ctx
    if top_p is not None:
        options["top_p"] = top_p

    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "stream": False,
        "options": options,
    }
    if response_format is not None:
        payload["format"] = response_format

    request = urllib.request.Request(
        url=f"{base_url}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    if not _OLLAMA_GATE.acquire(priority, effective_timeout):
        _record_meta(
            {"model": model, "elapsed_seconds": 0.0, "done_reason": "queue_timeout"},
            metadata_out,
        )
        return f"AI Error: Ollama busy; request timed out waiting for GPU slot after {effective_timeout:g}s"

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=effective_timeout) as response:
            raw_text = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        elapsed = time.perf_counter() - t0
        detail = _extract_http_error(exc)
        err_msg = f"AI Error: Ollama HTTP {exc.code} ({model}) - {detail}"
        runtime_kind = classify_ollama_runtime_error(err_msg)
        if exc.code >= 500 or runtime_kind in ("cuda_error", "oom_error", "llama_server_terminated"):
            cooldown_kind = runtime_kind or "http_500"
            cooldown_sec = _enter_runtime_cooldown(cooldown_kind)
            print(
                f"[Ollama RUNTIME FAILURE] kind={cooldown_kind} http={exc.code} "
                f"cooldown={cooldown_sec:.1f}s detail={detail}"
            )
        else:
            print(f"[Ollama ERROR] model={model} duration={elapsed:.2f}s http={exc.code} detail={detail}")
        _record_meta(
            {
                "model": model,
                "elapsed_seconds": round(elapsed, 2),
                "done_reason": f"http_{exc.code}",
                "runtime_error_kind": runtime_kind,
            },
            metadata_out,
        )
        return err_msg
    except urllib.error.URLError as exc:
        elapsed = time.perf_counter() - t0
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            _record_meta(
                {"model": model, "elapsed_seconds": round(elapsed, 2), "done_reason": "timeout"},
                metadata_out,
            )
            print(f"[Ollama TIMEOUT] model={model} duration={elapsed:.2f}s limit={effective_timeout:g}s")
            return f"AI Error: Ollama request timed out after {effective_timeout:g}s"
        _enter_runtime_cooldown("ollama_unavailable")
        _record_meta(
            {"model": model, "elapsed_seconds": round(elapsed, 2), "done_reason": "connection_error"},
            metadata_out,
        )
        return (
            f"AI Error: Unable to connect to Ollama at {base_url}. "
            "Ensure Ollama is running locally."
        )
    except (TimeoutError, socket.timeout):
        elapsed = time.perf_counter() - t0
        _record_meta(
            {"model": model, "elapsed_seconds": round(elapsed, 2), "done_reason": "timeout"},
            metadata_out,
        )
        print(f"[Ollama TIMEOUT] model={model} duration={elapsed:.2f}s limit={effective_timeout:g}s")
        return f"AI Error: Ollama request timed out after {effective_timeout:g}s"
    except Exception as exc:
        elapsed = time.perf_counter() - t0
        _record_meta(
            {"model": model, "elapsed_seconds": round(elapsed, 2), "done_reason": "error"},
            metadata_out,
        )
        return f"AI Error: {str(exc)}"
    finally:
        _OLLAMA_GATE.release()
    elapsed = time.perf_counter() - t0

    try:
        data: Any = json.loads(raw_text)
    except json.JSONDecodeError:
        _record_meta(
            {"model": model, "elapsed_seconds": round(elapsed, 2), "done_reason": "bad_payload"},
            metadata_out,
        )
        return "AI Error: Invalid JSON payload returned by Ollama"

    if not isinstance(data, dict):
        _record_meta(
            {"model": model, "elapsed_seconds": round(elapsed, 2), "done_reason": "malformed_payload"},
            metadata_out,
        )
        return "AI Error: Malformed response structure from Ollama"

    if data.get("error"):
        err_str = f"AI Error: Ollama error - {data['error']}"
        runtime_kind = classify_ollama_runtime_error(err_str)
        if runtime_kind:
            _enter_runtime_cooldown(runtime_kind)
        _record_meta(
            {
                "model": model,
                "elapsed_seconds": round(elapsed, 2),
                "done_reason": "ollama_error",
                "runtime_error_kind": runtime_kind,
            },
            metadata_out,
        )
        return err_str

    message = data.get("message")
    content = message.get("content") if isinstance(message, dict) else None

    meta = {
        "model": data.get("model", model),
        "elapsed_seconds": round(elapsed, 2),
        "done_reason": data.get("done_reason"),
        "prompt_eval_count": data.get("prompt_eval_count"),
        "eval_count": data.get("eval_count"),
        "total_duration": data.get("total_duration"),
        "truncated": data.get("done_reason") == "length",
        "response_length": len(content) if isinstance(content, str) else 0,
    }
    _record_meta(meta, metadata_out)

    print(
        "[Ollama] "
        f"model={meta['model']} "
        f"duration={elapsed:.2f}s "
        f"prompt_tokens={meta['prompt_eval_count']} "
        f"eval_tokens={meta['eval_count']} "
        f"done_reason={meta['done_reason']}"
    )
    if os.getenv("OLLAMA_DEBUG_DIAGNOSTICS") == "1" and isinstance(content, str):
        preview = content[:160].replace("\r", "\\r").replace("\n", "\\n")
        print(f"[Ollama PREVIEW] {preview}")
    if data.get("done_reason") == "length":
        print(
            f"[Ollama WARNING] Response hit num_predict={max_tokens} and may be truncated "
            f"(eval_count={data.get('eval_count')})."
        )

    if not isinstance(content, str) or not content.strip():
        return "AI Error: Empty response from Ollama"

    _clear_runtime_cooldown()
    return content


def check_ollama_health(timeout: float = 5.0) -> dict[str, Any]:
    """Verify Ollama reachability and whether the configured model is installed."""
    base_url, model, _ = get_ollama_config()
    request = urllib.request.Request(
        url=f"{base_url}/api/tags",
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        return {
            "ok": False,
            "base_url": base_url,
            "configured_model": model,
            "model_available": False,
            "error": str(exc),
        }

    models = [
        item.get("name")
        for item in (data.get("models", []) if isinstance(data, dict) else [])
        if isinstance(item, dict) and item.get("name")
    ]
    model_base = model.split(":", 1)[0]
    available = model in models or any(
        m == model or (":" not in model and m.split(":", 1)[0] == model_base)
        for m in models
    )
    return {
        "ok": True,
        "base_url": base_url,
        "configured_model": model,
        "model_available": available,
        "models": models,
    }
