"""Authenticated browser-to-uAgents bridge for NOVA Procurement.

Run: uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
The workspace and API are served from the same origin.
"""
from __future__ import annotations

import hmac
import json
import os
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from uagents_core.envelope import Envelope
from uagents_core.types import MsgStatus
from uagents.communication import send_sync_message
from uagents_core.identity import generate_user_address

from agents.audit_log import record_api_event
from agents.procurement_protocol import (
    DemandForecastRequest,
    FollowUpUpdateRequest,
    InventoryUpdateRequest,
    NegotiationPlanRequest,
    PurchaseOrderDraftRequest,
    QuotationAnalysisRequest,
    RFQPreparationRequest,
    SupplierResearchRequest,
)

MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()
API_TOKEN = os.getenv("NOVA_BRIDGE_API_TOKEN", "").strip()
QUERY_TIMEOUT = int(os.getenv("NOVA_BRIDGE_QUERY_TIMEOUT", "75"))
MAX_BODY_BYTES = 32_768
RATE_LIMIT = int(os.getenv("NOVA_BRIDGE_RATE_LIMIT", "30"))
RATE_WINDOW_SECONDS = 60

TASK_MODELS = {
    "supplier": SupplierResearchRequest,
    "quotes": QuotationAnalysisRequest,
    "rfq": RFQPreparationRequest,
    "negotiation": NegotiationPlanRequest,
    "po": PurchaseOrderDraftRequest,
    "followup": FollowUpUpdateRequest,
    "inventory": InventoryUpdateRequest,
    "forecast": DemandForecastRequest,
}

app = FastAPI(title="NOVA Procurement Bridge", docs_url=None, redoc_url=None)
bearer = HTTPBearer(auto_error=False)
_hits: dict[str, deque[float]] = defaultdict(deque)


@app.middleware("http")
async def request_size_guard(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "Request body too large."}, status_code=413)
    return await call_next(request)


def require_configuration() -> None:
    if not API_TOKEN or len(API_TOKEN) < 32:
        raise HTTPException(status_code=503, detail="Bridge authentication is not configured.")
    if not MANAGER_ADDRESS.startswith("agent1"):
        raise HTTPException(status_code=503, detail="Procurement Manager address is not configured.")


async def authenticate(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    require_configuration()
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer token required.")
    if not hmac.compare_digest(credentials.credentials, API_TOKEN):
        raise HTTPException(status_code=401, detail="Invalid bridge token.")

    now = time.monotonic()
    bucket = _hits[request.client.host if request.client else "unknown"]
    while bucket and now - bucket[0] > RATE_WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Rate limit exceeded.")
    bucket.append(now)
    return credentials.credentials


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "nova-procurement-bridge"}


@app.post("/api/tasks/{task}")
async def submit_task(
    task: str,
    request: Request,
    _token: str = Depends(authenticate),
) -> dict[str, Any]:
    model_type = TASK_MODELS.get(task)
    if model_type is None:
        raise HTTPException(status_code=404, detail="Unknown procurement task.")

    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Request body too large.")
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("JSON object required")
        message = model_type.model_validate(payload)
        if not str(getattr(message, "request_id", "")).strip():
            raise ValueError("request_id is required")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid task payload: {exc}") from exc

    started = time.monotonic()
    client_ip = request.client.host if request.client else "unknown"

    def audit(outcome: str, http_status: int) -> None:
        record_api_event(
            task=task, request_id=message.request_id, client_ip=client_ip,
            outcome=outcome, http_status=http_status,
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )

    try:
        envelope = await send_sync_message(
            destination=MANAGER_ADDRESS,
            message=message,
            sender=generate_user_address(),
            timeout=QUERY_TIMEOUT,
        )
    except Exception as exc:
        audit("manager_unreachable", 502)
        raise HTTPException(status_code=502, detail="Could not reach Procurement Manager.") from exc

    if isinstance(envelope, Envelope):
        try:
            result = json.loads(envelope.decode_payload())
            audit("completed", 200)
            return result
        except Exception as exc:
            audit("unreadable_manager_response", 502)
            raise HTTPException(status_code=502, detail="Manager returned an unreadable response.") from exc
    if envelope is None:
        audit("manager_timeout", 504)
        raise HTTPException(status_code=504, detail="Manager response timed out.")
    if isinstance(envelope, MsgStatus):
        audit("manager_delivery_failed", 502)
        raise HTTPException(status_code=502, detail=f"Manager message was not delivered: {envelope.status}")
    audit("unsupported_manager_response", 502)
    raise HTTPException(status_code=502, detail="Manager returned an unsupported response.")


app.mount("/", StaticFiles(directory="web", html=True), name="workspace")
