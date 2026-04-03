from __future__ import annotations

import json
import math
import time
from collections import Counter, deque
from collections.abc import Iterable
from threading import Lock
from typing import Any

from app.utils.time_utils import utc_now


_MAX_RUNTIME_EVENTS = 400
_RUNTIME_EVENTS: deque[dict[str, Any]] = deque(maxlen=_MAX_RUNTIME_EVENTS)
_RUNTIME_LOCK = Lock()


def elapsed_ms(start_time: float) -> int:
    return max(0, int(round((time.monotonic() - start_time) * 1000)))


def estimate_text_tokens(text: str | None) -> int:
    compact = " ".join((text or "").split())
    if not compact:
        return 0
    return max(1, math.ceil(len(compact) / 4))


def estimate_history_tokens(history: Iterable[dict[str, Any]] | None) -> int:
    total = 0
    for item in history or []:
        for part in item.get("parts", []):
            if isinstance(part, dict):
                total += estimate_text_tokens(part.get("text"))
            elif isinstance(part, str):
                total += estimate_text_tokens(part)
    return total


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(payload, ensure_ascii=False, default=str))


def _numeric_list(events: list[dict[str, Any]], key: str) -> list[float]:
    values: list[float] = []
    for event in events:
        value = event.get(key)
        if isinstance(value, (int, float)):
            values.append(float(value))
    return values


def _quantile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(len(ordered) * fraction) - 1))
    return ordered[index]


def _series_summary(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"count": 0, "avg": None, "p50": None, "p95": None, "max": None}
    return {
        "count": len(values),
        "avg": round(sum(values) / len(values), 2),
        "p50": round(_quantile(values, 0.50) or 0.0, 2),
        "p95": round(_quantile(values, 0.95) or 0.0, 2),
        "max": round(max(values), 2),
    }


def _top_counter(counter: Counter[str], *, limit: int = 5) -> list[dict[str, Any]]:
    return [
        {"label": label, "count": count}
        for label, count in counter.most_common(limit)
    ]


def _summarize_predict(events: list[dict[str, Any]]) -> dict[str, Any]:
    completed = [event for event in events if event.get("event") == "predict_completed"]
    failed = [event for event in events if event.get("event") == "predict_failed"]
    decision_counts = Counter(
        str(event.get("decision"))
        for event in completed
        if event.get("decision") is not None
    )
    review_reason_counts = Counter(
        str(event.get("review_reason"))
        for event in completed
        if event.get("review_reason")
    )
    quality_issue_counts: Counter[str] = Counter()
    for event in completed:
        for issue in event.get("quality_issues") or []:
            quality_issue_counts[str(issue)] += 1
    review_count = sum(1 for event in completed if event.get("review_required") is True)
    return {
        "total_requests": len(events),
        "completed": len(completed),
        "failed": len(failed),
        "review_rate": round(review_count / len(completed), 4) if completed else None,
        "latency_ms": _series_summary(_numeric_list(completed, "latency_ms")),
        "yolo_ms": _series_summary(_numeric_list(completed, "yolo_ms")),
        "confidence": _series_summary(_numeric_list(completed, "confidence")),
        "decision_counts": dict(decision_counts),
        "top_review_reasons": _top_counter(review_reason_counts),
        "top_quality_issues": _top_counter(quality_issue_counts),
    }


def _summarize_chat(events: list[dict[str, Any]]) -> dict[str, Any]:
    completed = [
        event
        for event in events
        if event.get("event") in {"chat_message_completed", "chat_image_completed"}
    ]
    failed = [
        event
        for event in events
        if event.get("event") in {"chat_message_failed", "chat_image_failed"}
    ]
    route_counts = Counter(
        str(event.get("route"))
        for event in completed
        if event.get("route")
    )
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    for event in completed:
        generation = event.get("generation") or {}
        usage = generation.get("usage") if isinstance(generation, dict) else {}
        if not isinstance(usage, dict):
            usage = {}
        prompt_tokens += int(usage.get("prompt_tokens") or 0)
        completion_tokens += int(usage.get("completion_tokens") or 0)
        total_tokens += int(usage.get("total_tokens") or 0)
    return {
        "total_requests": len(events),
        "completed": len(completed),
        "failed": len(failed),
        "latency_ms": _series_summary(_numeric_list(completed, "latency_ms")),
        "route_counts": dict(route_counts),
        "gemini_usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
    }


def _summarize_training(events: list[dict[str, Any]]) -> dict[str, Any]:
    queue_lags = _numeric_list(
        [event for event in events if event.get("event") == "training_run_claimed"],
        "queue_lag_ms",
    )
    completed = [event for event in events if event.get("event") == "training_run_completed"]
    failed = [event for event in events if event.get("event") == "training_run_failed"]
    return {
        "queued": sum(1 for event in events if event.get("event") == "training_run_queued"),
        "claimed": sum(1 for event in events if event.get("event") == "training_run_claimed"),
        "completed": len(completed),
        "failed": len(failed),
        "queue_lag_ms": _series_summary(queue_lags),
        "latest_promotion_metric": (
            completed[-1].get("promotion_metric")
            if completed and completed[-1].get("promotion_metric") is not None
            else None
        ),
        "latest_promoted": completed[-1].get("promoted") if completed else None,
    }


def get_runtime_observability_snapshot(*, recent_limit: int = 25) -> dict[str, Any]:
    with _RUNTIME_LOCK:
        events = list(_RUNTIME_EVENTS)

    predict_events = [
        event for event in events
        if str(event.get("event", "")).startswith("predict_")
    ]
    chat_events = [
        event for event in events
        if str(event.get("event", "")).startswith("chat_")
    ]
    training_events = [
        event for event in events
        if str(event.get("event", "")).startswith("training_run_")
    ]

    recent_events = [
        {
            "timestamp": event.get("timestamp"),
            "event": event.get("event"),
            "route": event.get("route"),
            "decision": event.get("decision"),
            "review_reason": event.get("review_reason"),
            "latency_ms": event.get("latency_ms"),
            "queue_lag_ms": event.get("queue_lag_ms"),
            "quality_issues": event.get("quality_issues"),
        }
        for event in events[-recent_limit:]
    ]

    return {
        "generated_at": events[-1].get("timestamp") if events else None,
        "buffered_events": len(events),
        "predict": _summarize_predict(predict_events),
        "chat": _summarize_chat(chat_events),
        "training": _summarize_training(training_events),
        "recent_events": recent_events,
    }


def structured_log(event: str, **fields: Any) -> None:
    payload = _normalize_payload(
        {
            "timestamp": utc_now().isoformat(),
            "event": event,
            **fields,
        }
    )
    with _RUNTIME_LOCK:
        _RUNTIME_EVENTS.append(payload)
    print(json.dumps(payload, ensure_ascii=False, default=str))
