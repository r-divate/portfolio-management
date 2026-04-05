from __future__ import annotations

import json
import logging
from contextvars import ContextVar
from typing import Any, Awaitable, Callable, TypeVar

from fastapi import FastAPI

from app.core.config import settings

logger = logging.getLogger(__name__)
T = TypeVar("T")

try:
    from judgeval.trace.tracer import Tracer
except Exception:  # pragma: no cover - optional dependency
    Tracer = None

_tracer = None
_event_index_var: ContextVar[int] = ContextVar("judgment_event_index", default=0)


def _serialize(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return _serialize(value.model_dump())
    if isinstance(value, dict):
        return {str(key): _serialize(val) for key, val in value.items()}
    if isinstance(value, list | tuple):
        return [_serialize(item) for item in value]
    return value


def _safe_set_attributes(metadata: dict[str, Any] | None) -> None:
    if not metadata or Tracer is None:
        return
    try:
        Tracer.set_attributes({key: _serialize(value) for key, value in metadata.items() if value is not None})
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment attribute update failed: %s", exc)


def configure_observability(app: FastAPI) -> None:
    global _tracer

    if not settings.agent_observability_enabled:
        return
    if Tracer is None:
        logger.warning("Judgment Labs observability is enabled, but judgeval is not installed.")
        return
    if not settings.judgment_api_key or not settings.judgment_org_id:
        logger.warning(
            "Judgment Labs observability is enabled, but JUDGMENT_API_KEY or JUDGMENT_ORG_ID is missing."
        )
        return
    try:
        _tracer = Tracer.init(
            project_name=settings.judgment_project_name,
            api_key=settings.judgment_api_key,
            organization_id=settings.judgment_org_id,
            environment=settings.app_env,
            resource_attributes={
                "service_name": app.title,
                "service_version": app.version,
                "environment": settings.app_env,
            },
        )
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment Labs observability setup failed: %s", exc)
        _tracer = None


def observability_active() -> bool:
    return settings.agent_observability_enabled and _tracer is not None


def capture_content_enabled() -> bool:
    return settings.agent_observability_capture_content


def ensure_tracer_active() -> bool:
    if _tracer is None:
        return False
    try:
        _tracer.set_active()
        return True
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment tracer activation failed: %s", exc)
        return False


def current_trace_id() -> str | None:
    if Tracer is None or not ensure_tracer_active():
        return None
    try:
        span = Tracer.get_current_span()
        span_context = span.get_span_context()
        if not getattr(span_context, "trace_id", None):
            return None
        return f"{span_context.trace_id:032x}"
    except Exception:  # pragma: no cover - defensive guard around SDK behavior
        return None


def set_trace_identity(*, user_id: str, session_id: str | None, metadata: dict[str, Any] | None = None) -> str | None:
    if Tracer is None or not ensure_tracer_active():
        return None
    try:
        Tracer.set_customer_id(user_id)
        if session_id:
            Tracer.set_session_id(session_id)
        _safe_set_attributes(metadata)
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment trace identity setup failed: %s", exc)
    return current_trace_id()


def record_event(event_name: str, **payload: Any) -> None:
    if Tracer is None or not ensure_tracer_active():
        return
    try:
        index = _event_index_var.get() + 1
        _event_index_var.set(index)
        Tracer.set_attribute(
            f"judgment.event.{index}",
            json.dumps({"event": event_name, "payload": _serialize(payload)}, default=str),
        )
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment event logging failed: %s", exc)


def flush_traces(timeout_millis: int = 30000) -> bool:
    if Tracer is None or _tracer is None or not ensure_tracer_active():
        return False
    try:
        return bool(Tracer.force_flush(timeout_millis))
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment trace flush failed: %s", exc)
        return False


def wrap_client(client: T) -> T:
    if Tracer is None or not ensure_tracer_active():
        return client
    client_type = type(client)
    if client_type.__module__.startswith("groq"):
        return client
    try:
        return Tracer.wrap(client)
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment client wrapping failed: %s", exc)
        return client


def run_in_span(name: str, fn: Callable[[], T], *, span_type: str = "function", metadata: dict[str, Any] | None = None) -> T:
    if Tracer is None or not ensure_tracer_active():
        return fn()

    try:
        @Tracer.observe(
            span_type=span_type,
            span_name=name,
            record_input=capture_content_enabled(),
            record_output=capture_content_enabled(),
        )
        def _wrapped() -> T:
            _safe_set_attributes(metadata)
            return fn()

        return _wrapped()
    except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
        logger.warning("Judgment span execution failed for %s: %s", name, exc)
        return fn()


def run_in_span_async(
    name: str,
    fn: Callable[[], Awaitable[T]],
    *,
    span_type: str = "function",
    metadata: dict[str, Any] | None = None,
) -> Awaitable[T]:
    async def _runner() -> T:
        if Tracer is None or not ensure_tracer_active():
            return await fn()

        try:
            @Tracer.observe(
                span_type=span_type,
                span_name=name,
                record_input=capture_content_enabled(),
                record_output=capture_content_enabled(),
            )
            async def _wrapped() -> T:
                _safe_set_attributes(metadata)
                return await fn()

            return await _wrapped()
        except Exception as exc:  # pragma: no cover - defensive guard around SDK behavior
            logger.warning("Judgment async span execution failed for %s: %s", name, exc)
            return await fn()

    return _runner()
