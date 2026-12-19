"""AgencyFlow V2: internal operator review queue. Keep behind private access."""
import hashlib
import json
import logging
import os
import re
import secrets
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Depends
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, ConfigDict, field_validator

router = APIRouter(prefix="/demo")
N8N = "http://n8n:5678"
log = logging.getLogger("agencyflow.demo")

def auth(x_demo_key: str = Header(default="")):
    key = os.getenv("DEMO_UI_KEY")
    if not key:
        raise HTTPException(503, "Operator gateway is not configured")
    if not secrets.compare_digest(key.encode(), x_demo_key.encode()):
        raise HTTPException(401, "Incorrect operator access key")

class Inquiry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
    request_key: UUID
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=254)
    message: str = Field(min_length=1, max_length=6000)
    budget_usd: float | None = Field(default=None, ge=0)
    @field_validator("email")
    @classmethod
    def check_email(cls, v):
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", v):
            raise ValueError("Invalid email address")
        return v

class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inquiry_id: str = Field(pattern=r"^INQ-[a-f0-9]{12}$")
    decision: Literal["approved", "rejected"]

def post_n8n(path, payload, header, env_name):
    key = os.getenv(env_name)
    if not key:
        raise HTTPException(503, "Missing gateway configuration: " + env_name)
    req = Request(N8N + path, data=json.dumps(payload, allow_nan=False).encode(),
                  headers={"Content-Type": "application/json", header: key}, method="POST")
    try:
        # No redirects: credentials must never be forwarded to another server.
        from urllib.request import build_opener, HTTPRedirectHandler
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        with build_opener(NoRedirect()).open(req, timeout=150) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise HTTPException(502, f"n8n returned HTTP {exc.code}; inspect Executions") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(502, "n8n response unavailable; inspect Executions") from exc
    if isinstance(result, list) and len(result) == 1:
        result = result[0]
    if not isinstance(result, dict):
        raise HTTPException(502, "Unexpected n8n response")
    return result

def approval_path(raw):
    parsed = urlsplit(raw)
    if not re.fullmatch(r"/webhook-waiting/\d+", parsed.path):
        raise HTTPException(422, "Unexpected approval path")
    if not re.fullmatch(r"signature=[a-fA-F0-9]{64}", parsed.query):
        raise HTTPException(422, "Invalid approval signature")
    return parsed.path + "?" + parsed.query

def db():
    import psycopg
    from psycopg.rows import dict_row
    try:
        return psycopg.connect(
            host=os.getenv("APP_DB_HOST", "postgres"),
            port=int(os.getenv("APP_DB_PORT", "5432")),
            dbname=os.getenv("APP_DB_NAME", "agencyflow_app"),
            user=os.getenv("APP_DB_USER", "agencyflow_app"),
            password=os.environ["APP_DB_PASSWORD"], connect_timeout=5,
            row_factory=dict_row,
        )
    except (psycopg.Error, KeyError, ValueError) as exc:
        raise HTTPException(503, "Application database unavailable; check configuration") from exc

class Store:
    # Each method commits independently; never hold a database transaction over a network call.
    def reserve(self, key, payload):
        fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()
        inquiry_id = "INQ-" + uuid4().hex[:12]
        with db() as conn:
            row = conn.execute("""
                INSERT INTO inquiries (inquiry_id, request_key, payload_hash, payload, status)
                VALUES (%s, %s, %s, %s::jsonb, 'analyzing')
                ON CONFLICT (request_key) DO NOTHING RETURNING *
                """, (inquiry_id, key, fingerprint, json.dumps(payload))).fetchone()
            if row:
                return row, True
            row = conn.execute("SELECT * FROM inquiries WHERE request_key=%s", (key,)).fetchone()
            if row["payload_hash"] != fingerprint:
                raise HTTPException(409, "This request key already belongs to different input")
            return row, False

    def pending(self, inquiry_id, review, path):
        with db() as conn:
            return conn.execute("""
                UPDATE inquiries SET status='pending_approval', review=%s::jsonb,
                approval_path=%s, expires_at=now()+interval '25 minutes', updated_at=now()
                WHERE inquiry_id=%s AND status='analyzing' RETURNING *
                """, (json.dumps(review), path, inquiry_id)).fetchone()

    def get(self, inquiry_id):
        with db() as conn:
            conn.execute("""UPDATE inquiries SET status='expired', updated_at=now()
                WHERE inquiry_id=%s AND status='pending_approval' AND expires_at<=now()""", (inquiry_id,))
            row = conn.execute("SELECT * FROM inquiries WHERE inquiry_id=%s", (inquiry_id,)).fetchone()
            if not row:
                raise HTTPException(404, "Inquiry not found")
            return row

    def list(self):
        with db() as conn:
            conn.execute("""UPDATE inquiries SET status='expired', updated_at=now()
                WHERE status='pending_approval' AND expires_at<=now()""")
            return conn.execute("SELECT * FROM inquiries ORDER BY created_at DESC LIMIT 50").fetchall()

    def claim(self, inquiry_id, decision):
        with db() as conn:
            return conn.execute("""
                UPDATE inquiries SET status='executing', decision=%s, updated_at=now()
                WHERE inquiry_id=%s AND status='pending_approval' AND expires_at>now()
                RETURNING *
                """, (decision, inquiry_id)).fetchone()

    def finish(self, inquiry_id, status, result, expected):
        with db() as conn:
            return conn.execute("""
                UPDATE inquiries SET status=%s, result=%s::jsonb, updated_at=now(),
                approval_path=NULL
                WHERE inquiry_id=%s AND status=%s RETURNING *
                """, (status, json.dumps(result), inquiry_id, expected)).fetchone()

store = Store()

def view(row):
    # Browser never receives the signed n8n approval URL, request hash or credentials.
    if row is None:
        raise HTTPException(409, "State changed; inspect inquiry before retrying")
    return {k: row.get(k) for k in ("inquiry_id", "status", "created_at", "updated_at",
              "expires_at", "payload", "review", "decision", "result")}

def safe_error(exc):
    if isinstance(exc, HTTPException):
        return str(exc.detail)[:250]
    return "Unexpected processing failure; inspect n8n and backend logs"

@router.get("", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(Path(__file__).with_name("demo.html").read_text(encoding="utf-8"),
                        headers={"Cache-Control": "no-store"})

@router.get("/inquiries", dependencies=[Depends(auth)])
def inquiries():
    return [view(row) for row in store.list()]

@router.get("/inquiries/{inquiry_id}", dependencies=[Depends(auth)])
def inquiry(inquiry_id: str):
    return view(store.get(inquiry_id))

@router.post("/intake", dependencies=[Depends(auth)])
def intake(data: Inquiry):
    payload = data.model_dump(exclude={"request_key"})
    row, fresh = store.reserve(data.request_key, payload)
    if not fresh:
        return view(row)
    ref = row["inquiry_id"]
    try:
        result = post_n8n("/webhook/client-inquiry", dict(payload, inquiry_id=ref),
                          "X-Intake-Key", "N8N_INTAKE_KEY")
        if (result.get("status") != "pending_approval" or
            not isinstance(result.get("approval_url"), str) or
            result.get("inquiry_id", ref) != ref):
            raise HTTPException(502, "Invalid pending approval response")
        path = approval_path(result["approval_url"])
        review = {k: result.get(k) for k in ("classification", "draft_response", "sources", "validation_issues")}
        if not isinstance(review["draft_response"], str) or not review["draft_response"].strip():
            raise HTTPException(502, "No draft returned")
        return view(store.pending(ref, review, path))
    except Exception as exc:
        log.warning("Inquiry %s analysis uncertain: %s", ref, type(exc).__name__)
        return view(store.finish(ref, "needs_reconciliation", {"detail": safe_error(exc)}, "analyzing"))

@router.post("/decision", dependencies=[Depends(auth)])
def decide(data: Decision):
    ref = data.inquiry_id
    row = store.claim(ref, data.decision)
    if row is None:
        return view(store.get(ref))
    try:
        result = post_n8n(approval_path(row["approval_path"]), {"decision": data.decision},
                          "X-Approval-Key", "N8N_APPROVAL_KEY")
        # Confirm the expected contract. Never silently report success after a partial failure.
        if data.decision == "approved":
            final = ("completed" if result.get("status") == "completed" and
                     result.get("human_approved") is True and result.get("crm_updated") is True and
                     result.get("lead_id") and result.get("task_id") else "needs_reconciliation")
        else:
            final = "rejected" if result.get("status") in {"not_approved", "rejected"} else "needs_reconciliation"
        if result.get("inquiry_id", ref) != ref:
            final = "needs_reconciliation"
        return view(store.finish(ref, final, result, "executing"))
    except Exception as exc:
        log.warning("Inquiry %s execution uncertain: %s", ref, type(exc).__name__)
        return view(store.finish(ref, "needs_reconciliation", {"detail": safe_error(exc)}, "executing"))
