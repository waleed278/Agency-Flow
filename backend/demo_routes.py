"""Local, trusted-operator demo gateway. Include this router in existing main.py."""
import json
import os
import re
import secrets
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Depends
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, ConfigDict, field_validator

router = APIRouter(prefix="/demo")
N8N = "http://n8n:5678"


def auth(x_demo_key: str = Header(default="")):
    key = os.getenv("DEMO_UI_KEY")
    if not key:
        raise HTTPException(503, "Demo gateway is not configured")
    if not secrets.compare_digest(key, x_demo_key):
        raise HTTPException(401, "Incorrect demo access key")


class Inquiry(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)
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
    approval_token: str = Field(max_length=512)
    decision: Literal["approved", "rejected"]


def post_n8n(path: str, payload: dict, header: str, env_name: str):
    key = os.getenv(env_name)
    if not key:
        raise HTTPException(503, "Missing gateway configuration: " + env_name)
    req = Request(
        N8N + path,
        data=json.dumps(payload, allow_nan=False).encode("utf-8"),
        headers={"Content-Type": "application/json", header: key},
        method="POST",
    )
    try:
        with urlopen(req, timeout=150) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise HTTPException(502, f"n8n returned HTTP {exc.code}; check Executions") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(502, "n8n response unavailable; check Executions before retrying") from exc
    if isinstance(result, list) and len(result) == 1:
        result = result[0]
    if not isinstance(result, dict):
        raise HTTPException(502, "Unexpected n8n response")
    return result


def approval_path(raw: str):
    parsed = urlsplit(raw)
    if not re.fullmatch(r"/webhook-waiting/\d+", parsed.path):
        raise HTTPException(422, "Unexpected approval path")
    if not re.fullmatch(r"signature=[a-fA-F0-9]{64}", parsed.query):
        raise HTTPException(422, "Missing or invalid approval signature")
    return parsed.path + "?" + parsed.query


@router.get("", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(
        Path(__file__).with_name("demo.html").read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@router.post("/intake", dependencies=[Depends(auth)])
def intake(data: Inquiry):
    payload = dict(data.model_dump(), inquiry_id="INQ-" + uuid4().hex[:12])
    result = post_n8n("/webhook/client-inquiry", payload, "X-Intake-Key", "N8N_INTAKE_KEY")
    if result.get("status") != "pending_approval" or not isinstance(result.get("approval_url"), str):
        raise HTTPException(502, "Expected a pending approval response; check Respond to Webhook")
    return {
        "inquiry_id": result.get("inquiry_id", payload["inquiry_id"]),
        "classification": result.get("classification"),
        "draft_response": result.get("draft_response"),
        "sources": result.get("sources", []),
        "validation_issues": result.get("validation_issues", []),
        "status": result["status"],
        "approval_token": approval_path(result["approval_url"]),
    }


@router.post("/decision", dependencies=[Depends(auth)])
def decide(data: Decision):
    path = approval_path(data.approval_token)
    return post_n8n(path, {"decision": data.decision}, "X-Approval-Key", "N8N_APPROVAL_KEY")
