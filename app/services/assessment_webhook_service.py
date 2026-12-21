"""Signed assessment webhook enqueue + SSRF-safe URL checks."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import secrets
from datetime import timedelta
from typing import Any, Optional
from urllib.parse import urlparse

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.models.assessment import AssessmentWebhookDelivery, AssessmentWebhookEndpoint
from app.logger import logger


ALLOWED_EVENTS = {
    "assessment_started",
    "assessment_completed",
    "submission_received",
    "evaluation_completed",
    "evaluation_failed",
    "result_published",
}


def validate_webhook_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"https", "http"}:
        raise ValueError("webhook URL must be http(s)")
    host = parsed.hostname or ""
    if host in {"localhost", "127.0.0.1", "::1"} and parsed.scheme == "http":
        return url  # allow local demo only over http
    # Block obvious private/link-local targets (allow only local http demos)
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            if not (parsed.scheme == "http" and host in {"127.0.0.1", "::1"}):
                raise ValueError("webhook URL must not target private infrastructure")
    elif host.endswith(".internal") or host in {"metadata.google.internal"}:
        raise ValueError("webhook URL host not allowed")
    if parsed.scheme == "http" and host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("non-local webhooks require https")
    return url


def create_endpoint(
    db: Session,
    *,
    client_id: int,
    url: str,
    events: list[str],
    secret: Optional[str] = None,
) -> AssessmentWebhookEndpoint:
    url = validate_webhook_url(url)
    bad = [e for e in events if e not in ALLOWED_EVENTS]
    if bad:
        raise HTTPException(status_code=400, detail=f"Unsupported events: {bad}")
    row = AssessmentWebhookEndpoint(
        client_id=client_id,
        url=url,
        secret=secret or secrets.token_urlsafe(24),
        events=events,
        is_active=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def enqueue_event(
    db: Session,
    *,
    client_id: int,
    event_type: str,
    payload: dict[str, Any],
) -> list[AssessmentWebhookDelivery]:
    if event_type not in ALLOWED_EVENTS:
        return []
    endpoints = list(
        db.scalars(
            select(AssessmentWebhookEndpoint).where(
                AssessmentWebhookEndpoint.client_id == client_id,
                AssessmentWebhookEndpoint.is_active.is_(True),
            )
        )
    )
    deliveries = []
    now = utcnow()
    for ep in endpoints:
        if event_type not in (ep.events or []):
            continue
        event_id = f"evt_{secrets.token_urlsafe(16)}"
        body = {
            "event_id": event_id,
            "event_type": event_type,
            "timestamp": now.isoformat() + "Z",
            "data": payload,
        }
        delivery = AssessmentWebhookDelivery(
            endpoint_id=ep.id,
            event_id=event_id,
            event_type=event_type,
            payload=body,
            status="pending",
            attempts=0,
            next_retry_at=now,
        )
        db.add(delivery)
        deliveries.append(delivery)
    if deliveries:
        db.commit()
        for d in deliveries:
            db.refresh(d)
            # Best-effort sync delivery for small scale; failures stay pending for retry
            try:
                deliver_once(db, delivery=d)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Webhook delivery failed: %s", exc)
    return deliveries


def sign_payload(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def deliver_once(db: Session, *, delivery: AssessmentWebhookDelivery) -> None:
    import httpx

    ep = db.get(AssessmentWebhookEndpoint, delivery.endpoint_id)
    if ep is None or not ep.is_active:
        delivery.status = "skipped"
        db.commit()
        return
    body = json.dumps(delivery.payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = sign_payload(ep.secret, body)
    headers = {
        "Content-Type": "application/json",
        "X-BTCCode-Signature": signature,
        "X-BTCCode-Event": delivery.event_type,
        "X-BTCCode-Event-Id": delivery.event_id,
        "X-BTCCode-Timestamp": str(delivery.payload.get("timestamp") or ""),
    }
    delivery.attempts += 1
    try:
        with httpx.Client(timeout=10.0, follow_redirects=False) as client:
            res = client.post(ep.url, content=body, headers=headers)
        if 200 <= res.status_code < 300:
            delivery.status = "delivered"
            delivery.last_error = None
            delivery.next_retry_at = None
        else:
            delivery.status = "pending" if delivery.attempts < 5 else "failed"
            delivery.last_error = f"HTTP {res.status_code}"
            delivery.next_retry_at = utcnow() + timedelta(minutes=2**delivery.attempts)
    except Exception as exc:  # noqa: BLE001
        delivery.status = "pending" if delivery.attempts < 5 else "failed"
        delivery.last_error = str(exc)[:500]
        delivery.next_retry_at = utcnow() + timedelta(minutes=2**delivery.attempts)
    db.commit()
