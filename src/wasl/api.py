"""FastAPI backend + static UI at /. Run: .cache/venv/Scripts/python -m uvicorn wasl.api:app --app-dir src --port 8000"""
import wasl.config  # noqa: F401  pins caches/temp to D: before torch/HF load

import logging
import os
import time
from datetime import date
from contextlib import asynccontextmanager
from pathlib import Path

from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from wasl.agents import LLM
from wasl.i18n import tr
from wasl.orchestrator import FlowError, Orchestrator, Pin, SessionState
from wasl.schemas import Need

log = logging.getLogger("wasl.api")
SESSIONS: dict[str, SessionState] = {}
STATIC = Path(__file__).parent / "static"


def preload_models() -> float:
    from wasl import retrieval
    t = time.time()
    prs = retrieval.practitioners()          # loads embedder + DB + vectors
    # warm with a realistic batch (profile-length texts, full batch): a 1-pair warm-up left the first real
    # build paying ~2s of one-off kernel/allocator setup
    from wasl import db
    docs = [f"{p.name}: {db.specialty_text(p)}. {db.works_text(p)}" for p in list(prs.values())[:32]]
    retrieval.embed(["مخرج أفلام وثائقية"] * 8, query=True)
    retrieval.rerank([("مخرج أفلام وثائقية. إخراج فيلم وثائقي قصير", d) for d in docs])
    return time.time() - t


@asynccontextmanager
async def lifespan(app: FastAPI):
    if getattr(app.state, "orch", None) is None:
        app.state.orch = Orchestrator(LLM())
    app.state.models_loaded = False
    if os.getenv("WASL_PRELOAD", "1") == "1":
        secs = preload_models()
        app.state.models_loaded = True
        log.warning("models preloaded in %.1fs", secs)
    yield


app = FastAPI(title="Wasl API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
                   allow_methods=["*"], allow_headers=["*"], allow_credentials=True)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


Lang = Literal["ar", "en"]


class StartIn(BaseModel):
    idea: str = Field(min_length=3)
    style_notes: str = ""
    lang: Lang = "ar"


class MessageIn(BaseModel):
    text: str = Field(min_length=1)
    lang: Lang | None = None  # active UI language (None = keep the session's)


class LangIn(BaseModel):
    lang: Lang


class BuildIn(BaseModel):
    lang: Lang | None = None
    needs: list[Need] | None = None
    drop_need_ids: list[str] = []
    pins: list[Pin] | None = None  # suggested members to build the team around (None = keep current)


class WhatIfIn(BaseModel):
    lang: Lang | None = None
    budget: int | None = Field(None, gt=0)
    deadline_shift_days: int | None = None
    allow_remote: bool | None = None
    pins: list[Pin] | None = None


class CardEditIn(BaseModel):
    lang: Lang | None = None
    start_date: date | None = None
    show_date: date | None = None   # تاريخ يوم العرض الرسمي
    deadline: date | None = None


class FundingIn(BaseModel):
    lang: Lang | None = None
    fields: dict
    accepted: bool = False   # terms and conditions checkbox


class ConcessionIn(BaseModel):
    concession_id: str
    lang: Lang | None = None


def _orch() -> Orchestrator:
    return app.state.orch


def _get(sid: str, lang: str | None = None) -> SessionState:
    st = SESSIONS.get(sid)
    if st is None:
        raise HTTPException(404, "session not found")
    if lang is not None:  # every call carries the active UI language: switching updates the session at once
        _orch().set_lang(st, lang)
    return st


def _run(fn, *a, **kw) -> dict:
    try:
        st = fn(*a, **kw)
    except FlowError as e:
        raise HTTPException(409, str(e))
    return _orch().view(st)


@app.get("/api/health")
def health():
    llm = _orch().llm
    return {"status": "ok", "models_loaded": bool(getattr(app.state, "models_loaded", False)),
            "llm_configured": bool(getattr(llm, "enabled", True)), "sessions": len(SESSIONS),
            # UI languages this backend renders data in: a backend built before English mode lacks this key,
            # so the frontend can warn that the backend needs a redeploy instead of silently showing Arabic
            "langs": ["ar", "en"]}


@app.get("/api/practitioners")
def practitioners(lang: Lang = "ar"):
    o = _orch()
    prs = o.prs
    out = []
    for p in sorted(prs.values(), key=lambda p: p.id):
        v = o.practitioner_view(p, lang)
        out.append({"id": p.id, "name": v["name"], "type": p.type, "entity_type": p.entity_kind,
                    "services": [tr(x, lang) for x in p.services], "specialty": v["specialty"],
                    "specialties": v["specialties"], "sectors": p.sectors, "city": v["city"], "remote_ok": p.remote_ok,
                    "typical_fee_min": p.price_min, "typical_fee_max": p.price_max,
                    "is_rising_talent": p.is_rising_talent, "verified_license": p.verified_license,
                    "gender": p.gender, "availability": [[str(a), str(b)] for a, b in p.availability],
                    "contact": v["contact"],
                    "collaborators": [{"id": c, "name": o.practitioner_view(prs[c], lang)["name"]}
                                      for c in sorted(p.collaborators) if c in prs],
                    "past_works": v["past_works"]})
    return out


@app.post("/api/sessions")
def start(body: StartIn):
    st = _orch().start(body.idea, body.style_notes, body.lang)
    SESSIONS[st.id] = st
    return _orch().view(st)


@app.get("/api/sessions/{sid}")
def get_session(sid: str, lang: Lang | None = None):
    return _orch().view(_get(sid, lang))


@app.post("/api/sessions/{sid}/lang")
def set_lang(sid: str, body: LangIn):
    """Language toggle: the session switches immediately (pending question, explanations, brief, report)."""
    return _run(lambda st: st, _get(sid, body.lang))


@app.post("/api/sessions/{sid}/message")
def message(sid: str, body: MessageIn):
    return _run(_orch().message, _get(sid, body.lang), body.text)


@app.post("/api/sessions/{sid}/card")
def edit_card(sid: str, body: CardEditIn):
    """Edit start / official show / delivery dates; schedule, team, report and critical deadlines follow."""
    return _run(_orch().update_card, _get(sid, body.lang), body.start_date, body.show_date, body.deadline)


@app.post("/api/sessions/{sid}/build-team")
def build_team(sid: str, body: BuildIn | None = None):
    body = body or BuildIn()
    return _run(_orch().build_team, _get(sid, body.lang), body.needs, body.drop_need_ids, body.pins)


@app.post("/api/sessions/{sid}/what-if")
def what_if(sid: str, body: WhatIfIn):
    return _run(_orch().what_if, _get(sid, body.lang), body.budget, body.deadline_shift_days, body.allow_remote,
                body.pins)


@app.post("/api/sessions/{sid}/reject/{need_id}")
def reject(sid: str, need_id: str, lang: Lang | None = None):
    return _run(_orch().reject, _get(sid, lang), need_id)


@app.get("/api/sessions/{sid}/funding-draft")
def funding_draft(sid: str, lang: Lang | None = None):
    """Funding application pre-filled by the agent + the pre-submission checklist."""
    try:
        return _orch().funding_draft(_get(sid, lang))
    except FlowError as e:
        raise HTTPException(409, str(e))


@app.post("/api/sessions/{sid}/funding-request")
def funding_request(sid: str, body: FundingIn):
    return _run(_orch().submit_funding, _get(sid, body.lang), body.fields, body.accepted)


@app.post("/api/sessions/{sid}/apply-concession")
def apply_concession(sid: str, body: ConcessionIn):
    return _run(_orch().apply_concession, _get(sid, body.lang), body.concession_id)
