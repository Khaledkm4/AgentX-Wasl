"""Explicit state machine: clarifying -> needs_review -> (built | infeasible). All state lives in SessionState."""
import logging
import re
import uuid
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel

from wasl import agents, db, deadlines, solver
from wasl.agents import ConcessionOption
from wasl.i18n import has_ar, norm_lang, tr
from wasl.schemas import Candidate, Need, Practitioner, ProjectCard, ScoreBreakdown, SolveResult, TrackedField

MAX_COORDINATOR_RETRIES = 2
MAX_FINAL_RETRIES = 1


class Overrides(BaseModel):
    budget: int | None = None
    shift_days: int = 0
    remote_needs: list[str] = []


class Pin(BaseModel):
    """User-suggested member: a DB practitioner (practitioner_id) or an external person (name + optional fee).
    `role` set: the owner picked "غير ذلك" / "Other" and typed a custom role; a new need with id `need_id` is
    created for it (and removed again when the pin is removed)."""
    need_id: str
    practitioner_id: str | None = None
    name: str | None = None
    estimated_cost: int | None = None
    role: str | None = None

    @property
    def pid(self) -> str:
        return self.practitioner_id or f"ext_{self.need_id}"


class TimelineItem(BaseModel):
    phase: str
    phase_ar: str
    start: date
    end: date
    roles: list[str]
    members: list[str]


class SessionState(BaseModel):
    id: str
    idea: str
    lang: Literal["ar", "en"] = "ar"        # active UI language: every user-facing text is produced/rendered in it
    style_notes: str = ""
    style_rationale: str = ""  # the Clarifier's tailored style proposal ("اقترح لي طابع مناسب")
    status: Literal["clarifying", "needs_review", "built", "infeasible"] = "clarifying"
    card: ProjectCard = ProjectCard()
    history: list[dict] = []
    turns: int = 0
    pending_field: str | None = None
    question: str | None = None
    quick_replies: list[str] = []
    candidates_pool: dict[str, list[Candidate]] = {}
    result: SolveResult | None = None
    explanations: dict[str, str] = {}
    explain_cache: dict[str, str] = {}  # "need_id|practitioner_id" -> text
    brief_intro: str = ""
    brief_intros: dict[str, str] = {}       # lang -> project intro (kept across language switches)
    tips: list[dict] = []                   # extra role suggestions outside the playbook: {"ar":..., "en":...}
    timeline: list[TimelineItem] = []
    brief: str = ""
    blocking: list[str] = []
    concessions: list[ConcessionOption] = []
    overrides: Overrides = Overrides()
    rejected: list[str] = []
    pins: list[Pin] = []
    custom_prs: dict[str, Practitioner] = {}  # external (non-DB) pinned people, keyed ext_<need_id>
    injected: list[tuple[str, str]] = []      # (need_id, pid) candidates added to the pool for pins
    retries: dict[str, int] = {"coordinator": 0, "final": 0}
    check: dict = {}
    events: list[str] = []
    consultation: list[dict] = []           # post-build Advisor chat: {"role": "user"|"assistant", "text": ...}
    advisor_quick_replies: list[str] = []
    notices: list[str] = []          # assistant messages shown before the next question (fit verdict, acks)
    funding_text: dict[str, dict] = {}   # lang -> agent-drafted application texts (title, summary, objectives, impact)
    funding_request: dict | None = None  # the submitted (demo) funding application
    budget_estimate: dict = {}       # {"low", "high", "recommended", "roles"} SAR: playbook roles x practitioner prices


log = logging.getLogger("wasl.orchestrator")


class FlowError(ValueError):
    pass


def _ek(t, nid: str, lang: str = "ar") -> str:
    """explain-cache key: the text depends on who fills the role, whether they carry an out-of-scope fee and the
    UI language (Arabic keys keep their historical form)."""
    return ("en|" if lang == "en" else "") + f"{nid}|{t.assignments[nid]}" + ("|oos" if nid in t.out_of_scope else "")


def _weights() -> dict[str, float]:
    from wasl.retrieval import WEIGHTS
    return WEIGHTS


class Orchestrator:
    def __init__(self, llm, search=None, practitioners: dict[str, Practitioner] | None = None, today: date | None = None):
        self.llm = llm
        self._search = search
        self._prs = practitioners
        self.today = today

    @property
    def prs(self) -> dict[str, Practitioner]:
        if self._prs is None:
            self._prs = db.load_practitioners(db.connect())
        return self._prs

    def search(self, needs, card):
        if self._search is None:
            from wasl import retrieval
            self._search = retrieval.search_all
        return self._search(needs, card)

    def _today(self) -> date:
        return self.today or date.today()

    # ---------- intake ----------
    def start(self, idea: str, style_notes: str = "", lang: str = "ar") -> SessionState:
        st = SessionState(id=uuid.uuid4().hex[:12], idea=idea, style_notes=style_notes, lang=norm_lang(lang))
        if style_notes.strip():  # style already given up-front: the final style question is skipped
            st.card.style = TrackedField(value=style_notes.strip()[:120], status="known")
        self._clarify(st, idea)
        return st

    def set_lang(self, st: SessionState, lang: str | None) -> SessionState:
        """Switch the session's UI language. Pending intake questions are re-asked, a built team's explanations and
        brief are regenerated (cached per language), everything else is rendered per language in view()."""
        if lang is None:
            return st
        lang = norm_lang(lang)
        if lang == st.lang:
            return st
        st.lang = lang
        st.events.append(f"language: {lang}")
        if st.status == "clarifying":
            agents.relocalize_question(st)
        elif st.status == "built" and st.result and st.result.team:
            self._explain_and_check(st)
        st.advisor_quick_replies = []
        return st

    def message(self, st: SessionState, text: str) -> SessionState:
        if st.status in ("built", "infeasible"):  # the chat never locks: keep consulting on the built project
            return self.consult(st, text)
        if st.status != "clarifying":
            raise FlowError("intake already finished; review the needs and call build-team")
        self._clarify(st, text)
        return st

    # ---------- post-build consultation ----------
    def consult(self, st: SessionState, text: str) -> SessionState:
        out = agents.consult(self.llm, self.advisor_context(st), st.consultation, text)
        st.consultation += [{"role": "user", "text": text}, {"role": "assistant", "text": out.answer}]
        st.advisor_quick_replies = out.quick_replies
        return st

    def advisor_context(self, st: SessionState) -> dict:
        """Everything the Advisor may ground its answers on (built card, team, budget, timeline, playbook).
        In English mode every name/role/place is given in English so the answer stays 100% English."""
        c, budget, lang = st.card, self.budget(st), st.lang
        L = (lambda x: tr(x, "en")) if lang == "en" else (lambda x: x)
        pb = agents.load_playbook(c.sector.value)
        if lang == "en":
            pb = {**pb, "permits": [L(x) for x in pb.get("permits", [])],
                  "typical_roles": [{**r, "role": L(r["role"])} for r in pb.get("typical_roles", [])],
                  "commonly_forgotten_needs": [{"role": L(x["role"]), "why": L(x["why"])}
                                               for x in pb.get("commonly_forgotten_needs", [])]}
        ctx = {"lang": lang, "idea": st.idea, "style_notes": L(st.style_notes), "status": st.status,
               "card": self._card_view(st),
               "team_mode": c.team_mode.value, "team_mode_label": agents.mode_label(c.team_mode.value, lang),
               "team_composition": agents.team_composition(st.card.needs, c.team_mode.value, lang),
               "needs": [{"role": agents.need_text(n, lang)["role"], "phase": n.phase,
                          "reason": agents.need_text(n, lang)["reason"], "remote_ok": n.remote_ok,
                          "window": [str(n.phase_window[0]), str(n.phase_window[1])]} for n in self.needs(st)],
               "overrides": st.overrides.model_dump(),
               "critical_deadlines": [a[lang] for a in self.deadlines(st)],
               "playbook": {k: pb.get(k) for k in ("phases", "typical_roles", "permits", "commonly_forgotten_needs")}}
        if st.status == "built" and st.result and st.result.team:
            t, prs = st.result.team, self._p(st)
            cost = {(x.need_id, x.practitioner_id): x.estimated_cost for cs in st.candidates_pool.values() for x in cs}
            team = []
            for n in st.card.needs:
                pid, bk = t.assignments[n.id], t.backups.get(n.id)
                o = t.out_of_scope.get(n.id)
                team.append({"role": agents.need_text(n, lang)["role"], "phase": n.phase, "member": L(prs[pid].name),
                             "city": L(prs[pid].city), "cost": t.cost_of(n.id, cost[n.id, pid]),
                             "out_of_scope": (o.note_en if lang == "en" else o.note_ar) if o else None,
                             "pinned_by_user": n.id in self._pin_map(st),
                             "entity": agents.entity_label(prs[pid].entity_type, lang) or None,
                             "custom_role": n.custom,
                             "contact": prs[pid].contact() if prs[pid].entity_type in agents.ENTITY_AR else None,
                             "why": st.explanations.get(n.id, ""),
                             "backup": L(prs[bk].name) if bk else None})
            ctx.update(team=team, timeline=[self._timeline_view(x, lang, st.card.needs) for x in st.timeline],
                       budget_breakdown={"budget": budget, "team_cost": t.total_cost,
                                         "remaining": (budget or 0) - t.total_cost,
                                         "per_role": {m["role"]: m["cost"] for m in team}})
        else:
            nd = {n.id: n for n in st.card.needs}
            blocking = agents.explain_blocking(st.result, nd, c.city.value, lang) if st.result else st.blocking
            labels = [x.label for x in agents.concession_options(st.result, nd, lang)] if st.result else []
            ctx.update(blocking=blocking, concessions=labels, budget=budget)
        return ctx

    def _clarify(self, st, text):
        try:
            prs = self.prs
        except Exception as e:  # no DB yet: the budget estimate falls back to per-role defaults
            log.warning("practitioners unavailable for the budget estimate: %s", e)
            prs = {}
        if agents.clarify(self.llm, st, text, self._today(), prs):
            st.card.needs = agents.requirements(self.llm, st)
            st.status = "needs_review"
            st.events.append("requirements ready for review")

    # ---------- team ----------
    def build_team(self, st: SessionState, needs: list[Need] | None = None, drop: list[str] = (),
                   pins: list[Pin] | None = None) -> SessionState:
        if st.status == "clarifying":
            raise FlowError("finish the intake first")
        if needs is not None:
            st.card.needs = needs
        st.card.needs = [n for n in st.card.needs if n.id not in set(drop)]
        if not st.card.needs:
            raise FlowError("no needs to staff")
        st.overrides, st.rejected, st.explain_cache = Overrides(), [], {}
        st.retries = {"coordinator": 0, "final": 0}
        st.candidates_pool = self.search([n for n in st.card.needs if not n.custom], st.card)
        st.injected = []
        self.set_pins(st, st.pins if pins is None else pins)
        self._solve_and_explain(st)
        return st

    def what_if(self, st: SessionState, budget: int | None = None, deadline_shift_days: int | None = None,
                allow_remote: bool | None = None, pins: list[Pin] | None = None) -> SessionState:
        self._need_pool(st)
        if pins is not None:
            self.set_pins(st, pins)
        if budget is not None:
            st.overrides.budget = budget
        if deadline_shift_days is not None:
            st.overrides.shift_days = deadline_shift_days
        if allow_remote is not None:
            st.overrides.remote_needs = [n.id for n in st.card.needs] if allow_remote else []
        self._solve_and_explain(st)
        return st

    def apply_concession(self, st: SessionState, concession_id: str) -> SessionState:
        self._need_pool(st)
        c = next((c for c in st.concessions if c.id == concession_id), None)
        if c is None:
            raise FlowError(f"unknown concession {concession_id}")
        if st.retries["coordinator"] >= MAX_COORDINATOR_RETRIES:
            raise FlowError("too many concessions applied; adjust budget/dates via what-if or rebuild")
        st.retries["coordinator"] += 1
        o = st.overrides
        if c.kind == "extra_budget_sar":
            o.budget = self.budget(st) + c.value
        elif c.kind == "shift_days":
            o.shift_days += c.value
        else:
            o.remote_needs = sorted(set(o.remote_needs) | set(c.value))
        st.events.append(f"concession applied: {c.label}")
        self._solve_and_explain(st)
        return st

    def reject(self, st: SessionState, need_id: str) -> SessionState:
        if st.status != "built" or st.result is None or st.result.team is None:
            raise FlowError("no team to modify")
        t = st.result.team
        if need_id not in t.assignments:
            raise FlowError(f"unknown need {need_id}")
        old, bk = t.assignments[need_id], t.backups.get(need_id)
        prs = self._p(st)
        st.events.append(f"{prs[old].name} declined {need_id}")
        if any(p.need_id == need_id for p in st.pins):  # a pinned member declined -> unpin, re-optimise
            self.set_pins(st, [p for p in st.pins if p.need_id != need_id])
            if not old.startswith("ext_"):
                st.rejected.append(old)
            self._solve_and_explain(st)
            return st
        st.rejected.append(old)
        if bk is None or bk in st.rejected:
            self._solve_and_explain(st)  # no backup -> re-solve without the decliner
            return st
        t.assignments[need_id] = bk
        t.out_of_scope.pop(need_id, None)  # backups are always in scope
        pool, needs = self.pool(st), self.needs(st)
        cost = {(c.need_id, c.practitioner_id): c.estimated_cost for cs in pool.values() for c in cs}
        t.total_cost = sum(t.cost_of(n, cost[n, p]) for n, p in t.assignments.items())
        ctx = solver._Ctx(needs, pool, self.budget(st), None, prs, {"city": st.card.city.value}, self._pin_map(st))
        t.backups = solver._backups(ctx, t.assignments, t.total_cost,
                                    {n: o.surcharge for n, o in t.out_of_scope.items()})
        t.notes = [n for n in t.notes if old not in n] + [f"{need_id}: swapped {old} -> {bk} (declined)"]
        self._explain_and_check(st)
        return st

    # ---------- project-card edits (start date / official show date / delivery deadline) ----------
    def update_card(self, st: SessionState, start_date: date | None = None, show_date: date | None = None,
                    deadline: date | None = None) -> SessionState:
        """Editing the start moves the whole schedule (deadline + every role window) by the same delta; editing the
        deadline rescales the role windows into the new span; the show date is a fixed external commitment.
        A built/infeasible team is re-solved on the new windows (availability is re-checked, no retrieval rerun)."""
        c, changed = st.card, []
        if start_date is not None and start_date != c.start_date.value:
            old = c.start_date.value
            if old is not None:
                d = start_date - old
                c.needs = [n.model_copy(update={"phase_window": (n.phase_window[0] + d, n.phase_window[1] + d)})
                           for n in c.needs]
                if c.deadline.value:
                    c.deadline = TrackedField(value=c.deadline.value + d, status=c.deadline.status)
                if c.show_date.value and c.show_date.status == "assumed":
                    c.show_date = TrackedField(value=c.show_date.value + d, status="assumed")
            c.start_date = TrackedField(value=start_date, status="known")
            if c.deadline.value and c.deadline.value <= start_date:
                c.deadline = TrackedField(value=start_date + timedelta(90), status="assumed")
            changed.append(f"start_date={start_date}")
        if deadline is not None and deadline != c.deadline.value:
            s, old = c.start_date.value, c.deadline.value
            if s is not None and deadline <= s:
                raise FlowError("deadline must be after the start date")
            if s is not None and old is not None and c.needs:
                k = (deadline - s).days / max((old - s).days, 1)

                def f(x: date) -> date:
                    return s + timedelta(round((x - s).days * k))
                c.needs = [n.model_copy(update={"phase_window": (f(n.phase_window[0]),
                                                                 max(f(n.phase_window[0]), f(n.phase_window[1])))})
                           for n in c.needs]
            if c.show_date.value and c.show_date.status == "assumed" and c.show_date.value == old:
                c.show_date = TrackedField(value=deadline, status="assumed")
            c.deadline = TrackedField(value=deadline, status="known")
            changed.append(f"deadline={deadline}")
        if show_date is not None and show_date != c.show_date.value:
            if c.start_date.value and show_date < c.start_date.value:
                raise FlowError("the official show date cannot be before the start date")
            c.show_date = TrackedField(value=show_date, status="known")
            changed.append(f"show_date={show_date}")
        if not changed:
            return st
        st.events.append("card edited: " + ", ".join(changed))
        if st.status in ("built", "infeasible") and st.candidates_pool:
            st.retries["final"] = 0
            self._solve_and_explain(st)
        return st

    # ---------- critical deadlines & constraints ----------
    def deadlines(self, st: SessionState) -> list[dict]:
        c = st.card
        if not c.sector.value:
            return []
        members = None
        if st.status == "built" and st.result and st.result.team:
            t, prs, eff = st.result.team, self._p(st), {n.id: n for n in self.needs(st)}
            members = [(n.role, prs[t.assignments[n.id]], eff[n.id]) for n in c.needs if n.id in t.assignments]
        return deadlines.compute(c, self.needs(st), agents.load_playbook(c.sector.value), self._today(),
                                 st.overrides.shift_days, members)

    # ---------- funding application (Cultural Development Fund) ----------
    def funding_requirements(self, st: SessionState) -> list[dict]:
        """What the funding requires (shown under the terms): the sector's permits (with deadlines) + standard documents."""
        en, c, items = st.lang == "en", st.card, []
        permits = [a for a in self.deadlines(st) if a.get("kind") == "permit"]
        if not permits and c.sector.value:
            pb = agents.load_playbook(c.sector.value)
            permits = [{"permit": p, "en": p, "date": None} for p in pb.get("permits", [])]
        for i, a in enumerate(permits):
            name = a.get("permit", "")
            if en:
                m = re.search(r"[“\"]([^”\"]+)[”\"]", a.get("en") or "")
                name = m.group(1) if m else tr(name, "en")
            items.append({"id": f"permit{i}", "kind": "permit", "due": a.get("date"), "text": name})
        for k, ar, en_text in agents.FUNDING_DOCS:
            items.append({"id": k, "kind": "doc", "due": None, "text": en_text if en else ar})
        return items

    def _funding_ready(self, st: SessionState):
        if st.status != "built":
            raise FlowError("the funding application opens once the team is built" if st.lang == "en"
                            else "نموذج طلب التمويل يتفعّل بعد ما يخلص بناء الفريق")

    def funding_draft(self, st: SessionState) -> dict:
        """The application form pre-filled by the agent from the conversation, the project card and the built team."""
        self._funding_ready(st)
        if st.lang not in st.funding_text:
            st.funding_text[st.lang] = agents.funding_draft_text(self.llm, st).model_dump()
        c, txt = st.card, st.funding_text[st.lang]
        city = c.city.value
        return {"title": txt["title"], "summary": txt["summary"], "objectives": txt["objectives"], "impact": txt["impact"],
                "sector": c.sector.value, "secondary_sectors": c.secondary_sectors,
                "city": (tr(city, "en") if st.lang == "en" else city) if city else "",
                "start_date": str(c.start_date.value) if c.start_date.value else "",
                "end_date": str(c.deadline.value) if c.deadline.value else "",
                "budget": c.budget.value, "requested_amount": c.budget.value,
                "budget_estimate": st.budget_estimate, "requirements": self.funding_requirements(st),
                "terms": [en_t if st.lang == "en" else ar_t for ar_t, en_t in agents.FUNDING_TERMS],
                "team": [{"role": m["role"], "name": m["practitioner"]["name"], "cost": m["estimated_cost"]}
                         for m in self.view(st).get("team", [])],
                "team_cost": st.result.team.total_cost if st.result and st.result.team else None,
                "submitted": st.funding_request}

    def submit_funding(self, st: SessionState, fields: dict, accepted: bool) -> SessionState:
        self._funding_ready(st)
        if not accepted:
            raise FlowError("accept the terms and conditions before submitting" if st.lang == "en"
                            else "وافق على الشروط والأحكام قبل إرسال الطلب")
        amount = fields.get("requested_amount")
        if not isinstance(amount, (int, float)) or amount <= 0:
            raise FlowError("enter the requested amount" if st.lang == "en" else "اكتب المبلغ المطلوب")
        st.funding_request = {"ref": f"CDF-{st.id[:6].upper()}-{len(st.events) + 1:03d}",
                              "submitted_at": str(self._today()), "fields": fields, "accepted_terms": True}
        if st.card.funding.value != "requested":
            st.card.funding = TrackedField(value="requested", status="known")
        st.events.append("funding application prepared")
        return st

    # ---------- pins (suggested members) ----------
    def _p(self, st) -> dict[str, Practitioner]:
        return {**self.prs, **st.custom_prs} if st.custom_prs else self.prs

    def _pin_map(self, st) -> dict[str, str]:
        return {p.need_id: p.pid for p in st.pins}

    def set_pins(self, st: SessionState, pins: list[Pin]):
        """Validate pins; make sure each pinned person is a candidate for their role (synthesised if needed).
        The solver then treats them as hard constraints and optimises the rest of the team around them."""
        self._sync_custom_needs(st, pins)
        nids = {n.id for n in st.card.needs}
        clean, roles, people = [], set(), set()
        for p in pins:
            if p.need_id not in nids:
                continue  # pin on a dropped role
            if p.practitioner_id is None and not (p.name or "").strip():
                raise FlowError(f"pin for {p.need_id}: choose a practitioner or type a name")
            if p.practitioner_id is not None and p.practitioner_id not in self.prs:
                raise FlowError(f"unknown practitioner {p.practitioner_id}")
            if p.need_id in roles or (p.practitioner_id and p.practitioner_id in people):
                raise FlowError("each role and each practitioner can be pinned only once")
            if p.estimated_cost is not None and p.estimated_cost < 0:
                raise FlowError("estimated cost must be >= 0")
            roles.add(p.need_id)
            people.add(p.practitioner_id)
            clean.append(p)
        for nid, pid in st.injected:  # drop candidates synthesised for previous pins (custom roles may be gone)
            if nid in st.candidates_pool:
                st.candidates_pool[nid] = [c for c in st.candidates_pool[nid] if c.practitioner_id != pid]
        st.injected, st.custom_prs, st.pins = [], {}, clean
        st.rejected = [r for r in st.rejected if r not in {p.pid for p in clean}]
        needs = {n.id: n for n in self.needs(st)}
        for p in clean:
            n, pid = needs[p.need_id], p.pid
            pool = st.candidates_pool.setdefault(p.need_id, [])
            if p.practitioner_id is None:
                fee = p.estimated_cost or 0
                st.custom_prs[pid] = Practitioner(
                    id=pid, name=p.name.strip(), type="individual", specialties=[n.role], sectors=[n.sector],
                    city=st.card.city.value or "", remote_ok=True, price_min=max(fee, 1), price_max=max(fee, 1),
                    availability=[(date(2000, 1, 1), date(2100, 12, 31))], past_works=[], verified_license=False,
                    is_rising_talent=False, is_demo=False)
                cost, sb = fee, ScoreBreakdown(specialty=1, past_work_similarity=0, location=1, budget=1, availability=1)
            else:
                c = next((c for c in pool if c.practitioner_id == pid), None)
                if c is not None and (p.estimated_cost is None or p.estimated_cost == c.estimated_cost):
                    continue  # already a retrieved candidate: keep its real score
                if c is not None:
                    pool.remove(c)  # user-agreed fee overrides the estimate
                cost, sb = self._pin_candidate(self.prs[pid], n, st, c)
                cost = p.estimated_cost if p.estimated_cost is not None else cost
            score = sum(w * getattr(sb, f) for f, w in _weights().items())
            pool.append(Candidate(practitioner_id=pid, need_id=p.need_id, estimated_cost=cost, score=round(score, 4),
                                  score_breakdown=sb, is_available=True, location_match=True))
            st.injected.append((p.need_id, pid))
        if clean:
            prs = self._p(st)
            st.events.append("pinned: " + ", ".join(f"{prs[p.pid].name} -> {needs[p.need_id].role}" for p in clean))

    CUSTOM_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

    def _sync_custom_needs(self, st: SessionState, pins: list[Pin]):
        """Custom roles ("غير ذلك" / "Other"): one need per pin that carries a typed role; custom needs whose pin is
        gone are dropped (with their candidate pool)."""
        want = {}
        for p in pins:
            if p.role is None:
                continue
            role = p.role.strip()
            if not role:
                raise FlowError("type the custom role name" if st.lang == "en" else "اكتب اسم الدور المطلوب")
            if not self.CUSTOM_ID.match(p.need_id):
                raise FlowError(f"invalid custom role id {p.need_id}")
            want[p.need_id] = role[:60]
        regular = {n.id for n in st.card.needs if not n.custom}
        if regular & set(want):
            raise FlowError("custom role id clashes with an existing role")
        c = st.card
        keep = [n if not n.custom else n.model_copy(update={"role": want[n.id]})
                for n in c.needs if not n.custom or n.id in want]
        have = {n.id for n in keep}
        start, end = c.start_date.value, c.deadline.value
        if start is None or end is None:
            span = [n.phase_window for n in c.needs] or [(self._today(), self._today() + timedelta(90))]
            start, end = start or min(a for a, _ in span), end or max(b for _, b in span)
        for nid, role in want.items():
            if nid not in have:
                keep.append(Need(id=nid, role=role, sector=c.sector.value or "", reason=agents.CUSTOM_REASON,
                                 reason_en=agents.CUSTOM_REASON_EN, importance=0.5, confidence=1.0,
                                 phase="full_project", phase_window=(start, max(start, end)), remote_ok=True,
                                 mentioned=True, custom=True))
        gone = {n.id for n in c.needs if n.custom} - set(want)
        for nid in gone:
            st.candidates_pool.pop(nid, None)
        c.needs = keep
        if gone or set(want) - have:
            st.events.append("custom roles: " + (", ".join(want.values()) or "none"))

    def _pin_candidate(self, pr: Practitioner, n: Need, st, c: Candidate | None):
        from wasl.retrieval import coverage, est_cost
        if c is not None:
            return c.estimated_cost, c.score_breakdown
        city = st.card.city.value
        return est_cost(pr), ScoreBreakdown(
            specialty=1.0 if n.sector in pr.sectors else 0.5, past_work_similarity=0.0, budget=1.0,
            location=1.0 if city is None or pr.city == city else (0.6 if pr.remote_ok else 0.0),
            availability=round(coverage(pr, n.phase_window), 4))

    # ---------- effective inputs ----------
    def budget(self, st) -> int | None:
        return st.overrides.budget if st.overrides.budget is not None else st.card.budget.value

    def needs(self, st) -> list[Need]:
        d, rem = timedelta(st.overrides.shift_days), set(st.overrides.remote_needs)
        return [n.model_copy(update={"phase_window": (n.phase_window[0] + d, n.phase_window[1] + d),
                                     "remote_ok": n.remote_ok or n.id in rem}) for n in st.card.needs]

    def pool(self, st) -> dict[str, list[Candidate]]:
        bad = set(st.rejected)
        return {k: [c for c in v if c.practitioner_id not in bad] for k, v in st.candidates_pool.items()}

    def _need_pool(self, st):
        if not st.candidates_pool:
            raise FlowError("build the team first")

    # ---------- pipeline: solve -> coordinate -> explain -> final check ----------
    def _solve(self, st) -> SolveResult:
        return solver.solve(self.needs(st), self.pool(st), self.budget(st), prefs={"city": st.card.city.value},
                            practitioners=self._p(st), pins=self._pin_map(st))

    def _solve_and_explain(self, st):
        res = self._solve(st)
        st.result = res
        if not res.feasible:  # Coordinator: translate diagnosis into user-facing choices
            nd = {n.id: n for n in st.card.needs}
            st.status = "infeasible"
            st.blocking = agents.explain_blocking(res, nd, st.card.city.value)
            st.concessions = agents.concession_options(res, nd)
            st.explanations, st.timeline, st.brief = {}, [], ""
            st.check = {"ok": False, "issues": ["infeasible"]}
            return
        st.status, st.blocking, st.concessions = "built", [], []
        self._explain_and_check(st)

    def _members(self, st) -> list[dict]:
        t, needs = st.result.team, {n.id: n for n in st.card.needs}
        team_ids = set(t.assignments.values())
        cand = {(c.need_id, c.practitioner_id): c for cs in st.candidates_pool.values() for c in cs}
        prs = self._p(st)
        return [agents.member_facts(nid, needs[nid], prs[pid], cand.get((nid, pid)), team_ids, prs,
                                    t.out_of_scope.get(nid), st.lang)
                for nid, pid in t.assignments.items()]

    def _explain_and_check(self, st):
        needs, budget, city = self.needs(st), self.budget(st), st.card.city.value
        prs, pinned = self._p(st), set(self._pin_map(st))
        issues = agents.check_team(st.result, needs, budget, city, st.candidates_pool, prs, pinned)
        if issues and st.retries["final"] < MAX_FINAL_RETRIES:  # one solver retry
            st.retries["final"] += 1
            st.events.append(f"final check failed ({issues}); re-solving")
            res = self._solve(st)
            if not res.feasible:
                return self._solve_and_explain(st)
            st.result = res
            issues = agents.check_team(res, needs, budget, city, st.candidates_pool, prs, pinned)
        t, lang = st.result.team, st.lang
        st.brief_intro = st.brief_intros.get(lang, "") if (st.brief_intros or lang == "en") else st.brief_intro
        members = self._members(st)
        project = {"idea": st.idea, "style_notes": st.style_notes, "sector": st.card.sector.value,
                   "city": tr(city, lang), "budget": budget, "lang": lang,
                   "team_mode": agents.mode_label(st.card.team_mode.value, lang),
                   "team_composition": agents.team_composition(st.card.needs, st.card.team_mode.value, lang)}
        text_issues = []
        for attempt in range(MAX_FINAL_RETRIES + 2):  # LLM, one LLM retry, then grounded templates
            todo = [m for m in members if _ek(t, m["need_id"], lang) not in st.explain_cache]
            if todo or not st.brief_intro:
                if attempt <= MAX_FINAL_RETRIES:
                    out = agents.explain(self.llm, todo, project, need_intro=not st.brief_intro, lang=lang)
                else:
                    out = agents.ExplainOut(explanations={m["need_id"]: agents.template_explanation(m) for m in todo},
                                            brief_intro=st.brief_intro or self._default_intro(st))
                for m in todo:
                    st.explain_cache[_ek(t, m["need_id"], lang)] = out.explanations[m["need_id"]]
                intro = out.brief_intro if not (lang == "en" and has_ar(out.brief_intro)) else ""
                st.brief_intro = st.brief_intro or intro or self._default_intro(st)
            st.explanations = {nid: st.explain_cache[_ek(t, nid, lang)] for nid in t.assignments}
            text_issues = agents.check_texts({**st.explanations, "brief": st.brief_intro}, t.assignments, prs,
                                             t.backups)
            if not text_issues:
                break
            st.events.append(f"final check: grounding issues {text_issues}; regenerating")
            bad = {i.split(":")[0] for i in text_issues}
            if "brief" in bad:
                st.brief_intro = ""
            for nid in bad - {"brief"}:
                st.explain_cache.pop(_ek(t, nid, lang), None)
        st.brief_intros[lang] = st.brief_intro
        st.timeline = self._timeline(st)
        st.brief = self._brief(st)
        st.check = {"ok": not issues and not text_issues, "issues": issues + text_issues}

    def _default_intro(self, st) -> str:
        if st.lang == "en":
            idea = st.idea[:200] if not has_ar(st.idea) else ""
            sec = agents.SECTORS_EN.get(st.card.sector.value, "cultural")
            return (f"A {sec} project in {tr(st.card.city.value, 'en')}" + (f": {idea}" if idea else
                    f", delivered between {st.card.start_date.value} and {st.card.deadline.value}.")).strip()
        return f"مشروع {agents.SECTORS.get(st.card.sector.value, '')} في {st.card.city.value}: {st.idea[:200]}"

    def _timeline(self, st) -> list[TimelineItem]:
        t, groups, prs = st.result.team, {}, self._p(st)
        for n in self.needs(st):
            groups.setdefault(n.phase, []).append(n)
        out = [TimelineItem(phase=ph, phase_ar=agents.PHASES_AR.get(ph, ph), start=min(n.phase_window[0] for n in ns),
                            end=max(n.phase_window[1] for n in ns), roles=[n.role for n in ns],
                            members=[prs[t.assignments[n.id]].name for n in ns]) for ph, ns in groups.items()]
        return sorted(out, key=lambda x: x.start)

    def _brief(self, st) -> str:
        if st.lang == "en":
            return self._brief_en(st)
        t, c, prs, pins = st.result.team, st.card, self._p(st), self._pin_map(st)
        cost = {(x.need_id, x.practitioner_id): x.estimated_cost for cs in st.candidates_pool.values() for x in cs}
        d = timedelta(st.overrides.shift_days)
        budget = self.budget(st)
        lines = [f"موجز المشروع — {agents.SECTORS.get(c.sector.value, c.sector.value)}", "", st.brief_intro, "",
                 f"المدينة: {c.city.value} | الفترة: {c.start_date.value + d} ← {c.deadline.value + d}"
                 + (f" | يوم العرض الرسمي: {c.show_date.value}" if c.show_date.value else ""),
                 f"الميزانية: {budget:,} ريال | التكلفة التقديرية للفريق: {t.total_cost:,} ريال"]
        if c.style.value:
            lines.append(f"طابع العمل: {c.style.value}")
        if c.team_mode.value:
            lines.append(f"تكوين الفريق: {agents.mode_label(c.team_mode.value, 'ar')}")
        lines += [agents.team_composition(st.card.needs, c.team_mode.value, "ar"), "", "الفريق:"]
        for n in st.card.needs:
            pid = t.assignments[n.id]
            bk = t.backups.get(n.id)
            oos = t.out_of_scope.get(n.id)
            fee = t.cost_of(n.id, cost[n.id, pid])
            share = f" — {fee / budget:.1%} من الميزانية" if budget else ""
            ent = agents.entity_label(prs[pid].entity_type, "ar")
            lines.append(f"- {n.role}: {prs[pid].name} (~{fee:,} ريال{share})"
                         + (f" [{ent}]" if ent else "") + (" [دور مخصص]" if n.custom else "")
                         + self._contact_line(prs[pid], "ar")
                         + (" [مقترح من صاحب المشروع]" if n.id in pins else "")
                         + (f" [تشمل +{oos.surcharge:,} ريال: {agents.OOS_MARK}]" if oos else "")
                         + (f" — البديل: {prs[bk].name}" if bk else ""))
        lines += ["", "الجدول الزمني:"]
        lines += [f"- {x.phase_ar}: {x.start} ← {x.end} ({'، '.join(x.roles)})" for x in st.timeline]
        permits = agents.load_playbook(c.sector.value).get("permits", [])
        if permits:
            lines += ["", "التصاريح المطلوبة:"] + [f"- {p}" for p in permits]
        crit = [a["ar"] for a in self.deadlines(st) if a["severity"] != "info"]
        if crit:
            lines += ["", "المواعيد الحرجة والالتزامات:"] + [f"- {x}" for x in crit]
        return "\n".join(lines)

    def _brief_en(self, st) -> str:
        t, c, prs, pins = st.result.team, st.card, self._p(st), self._pin_map(st)
        L = lambda x: tr(x, "en")  # noqa: E731
        cost = {(x.need_id, x.practitioner_id): x.estimated_cost for cs in st.candidates_pool.values() for x in cs}
        d = timedelta(st.overrides.shift_days)
        budget = self.budget(st)
        sec = agents.SECTORS_EN.get(c.sector.value, c.sector.value or "")
        lines = [f"Project brief — {sec[:1].upper() + sec[1:]}", "", st.brief_intro, "",
                 f"City: {L(c.city.value)} | Period: {c.start_date.value + d} → {c.deadline.value + d}"
                 + (f" | Official show date: {c.show_date.value}" if c.show_date.value else ""),
                 f"Budget: SAR {budget:,} | Estimated team cost: SAR {t.total_cost:,}"]
        if c.style.value:
            lines.append(f"Work style: {L(c.style.value)}")
        if c.team_mode.value:
            lines.append(f"Team setup: {agents.mode_label(c.team_mode.value, 'en')}")
        lines += [agents.team_composition(st.card.needs, c.team_mode.value, "en"), "", "Team:"]
        for n in st.card.needs:
            pid = t.assignments[n.id]
            bk = t.backups.get(n.id)
            oos = t.out_of_scope.get(n.id)
            fee = t.cost_of(n.id, cost[n.id, pid])
            share = f" — {fee / budget:.1%} of budget" if budget else ""
            ent = agents.entity_label(prs[pid].entity_type, "en")
            lines.append(f"- {agents.need_text(n, 'en')['role']}: {L(prs[pid].name)} (~SAR {fee:,}{share})"
                         + (f" [{ent}]" if ent else "") + (" [custom role]" if n.custom else "")
                         + self._contact_line(prs[pid], "en")
                         + (" [suggested by the project owner]" if n.id in pins else "")
                         + (f" [includes +SAR {oos.surcharge:,}: {agents.OOS_MARK_EN}]" if oos else "")
                         + (f" — backup: {L(prs[bk].name)}" if bk else ""))
        lines += ["", "Timeline:"]
        lines += [f"- {x['phase_en']}: {x['start']} → {x['end']} ({', '.join(x['roles'])})"
                  for x in (self._timeline_view(x, "en", st.card.needs) for x in st.timeline)]
        permits = agents.load_playbook(c.sector.value).get("permits", [])
        if permits:
            lines += ["", "Required permits:"] + [f"- {L(p)}" for p in permits]
        crit = [a["en"] for a in self.deadlines(st) if a["severity"] != "info"]
        if crit:
            lines += ["", "Critical deadlines & constraints:"] + [f"- {x}" for x in crit]
        return "\n".join(lines)

    @staticmethod
    def _contact_line(p: Practitioner, lang: str) -> str:
        """Company contact for agencies / full-service companies in the brief (phone, email, website)."""
        if p.entity_type not in ("specialized_agency", "full_company"):
            return ""
        bits = [x for x in (p.company_phone or p.phone, p.company_email or p.email, p.company_website) if x]
        return f" — {'تواصل' if lang == 'ar' else 'contact'}: {' | '.join(bits)}" if bits else ""

    # ---------- per-language rendering helpers ----------
    @staticmethod
    def _timeline_view(x: "TimelineItem", lang: str, needs: list[Need] = ()) -> dict:
        d = x.model_dump(mode="json")
        d["phase_en"] = agents.PHASES_EN.get(x.phase, x.phase).capitalize()
        if lang == "en":
            en = {n.role: agents.need_text(n, "en")["role"] for n in needs}
            d["roles"] = [en.get(r) or tr(r, "en") for r in x.roles]
            d["members"] = [tr(m, "en") for m in x.members]
        return d

    def _card_view(self, st) -> dict:
        c = st.card.model_dump(mode="json", exclude={"needs"})
        c["team_mode"]["label"] = agents.mode_label(c["team_mode"]["value"], st.lang) or None
        if st.lang == "en":
            for k in ("city", "style"):
                if c[k]["value"]:
                    c[k]["value"] = tr(c[k]["value"], "en")
        return c

    @staticmethod
    def practitioner_view(p: Practitioner, lang: str) -> dict:
        """Localised public fields of a practitioner (names, city, specialties, works, company)."""
        L = (lambda x: tr(x, "en")) if lang == "en" else (lambda x: x)
        contact = p.contact()
        if contact.get("company") and lang == "en":
            contact["company"] = {**contact["company"], "name": L(contact["company"]["name"])}
        return {"name": L(p.name), "city": L(p.city), "specialties": [L(x) for x in p.specialties],
                "specialty": (", " if lang == "en" else "، ").join(L(x) for x in p.specialties),
                "past_works": [{**w.model_dump(), "title": L(w.title), "role": L(w.role),
                                "description": L(w.description)} for w in p.past_works],
                "contact": contact}

    # ---------- per-member facts for the team cards ----------
    @staticmethod
    def _availability(p: Practitioner, win, span) -> dict:
        """full=True when one availability block covers the whole project (start -> max(deadline, show))."""
        s, e = span
        full = bool(s and e) and any(a <= s and e <= b for a, b in p.availability)
        iv = next(((a, b) for a, b in p.availability if a <= win[0] and win[1] <= b), None)
        if iv is None and p.availability:  # pinned member outside their availability: closest block by overlap
            iv = max(p.availability, key=lambda ab: (min(ab[1], win[1]) - max(ab[0], win[0])).days)
        return {"full": full, "covers_role": any(a <= win[0] and win[1] <= b for a, b in p.availability),
                "from": str(iv[0]) if iv else None, "to": str(iv[1]) if iv else None,
                "role_from": str(win[0]), "role_to": str(win[1])}

    @staticmethod
    def _location(p: Practitioner, city: str | None, oos: bool) -> dict:
        if oos:
            return {"kind": "out_of_scope", "city": p.city, "surcharge_pct": round(solver.DEFAULTS["oos_rate"] * 100)}
        if city is None or p.city == city:
            return {"kind": "local", "city": p.city}
        return {"kind": "remote", "city": p.city}

    # ---------- view ----------
    def view(self, st: SessionState) -> dict:
        lang = st.lang
        L = (lambda x: tr(x, "en")) if lang == "en" else (lambda x: x)
        needs = []
        for n in st.card.needs:
            d = n.model_dump(mode="json")
            d.update(agents.need_text(n, lang), role_ar=n.role)
            needs.append(d)
        out = {"session_id": st.id, "status": st.status, "lang": lang,
               "card": self._card_view(st),
               "question": st.question, "quick_replies": st.quick_replies,
               "needs": needs, "events": st.events[-10:],
               "tips": [t[lang] for t in st.tips if lang != "en" or not has_ar(t["en"])],
               "pins": [p.model_dump() for p in st.pins],
               "consultation": st.consultation[-20:], "consultation_count": len(st.consultation),
               "advisor_quick_replies": st.advisor_quick_replies,
               "style_rationale": st.style_rationale,
               "notices": st.notices, "budget_estimate": st.budget_estimate, "funding_request": st.funding_request,
               "deadlines": [{**a, **{k: L(a[k]) for k in ("member", "role", "permit") if a.get(k)}}
                             for a in self.deadlines(st)]}
        if st.status in ("built", "infeasible"):
            nd = {n.id: n for n in st.card.needs}
            blocking, concessions = st.blocking, [c.model_dump() for c in st.concessions]
            if lang == "en" and st.status == "infeasible" and st.result:
                blocking = agents.explain_blocking(st.result, nd, st.card.city.value, "en")
                concessions = [c.model_dump() for c in agents.concession_options(st.result, nd, "en")]
            out.update(budget=self.budget(st), overrides=st.overrides.model_dump(), check=st.check,
                       blocking=blocking, concessions=concessions)
        if st.status == "built":
            t, prs, pins = st.result.team, self._p(st), self._pin_map(st)
            cand = {(c.need_id, c.practitioner_id): c for cs in st.candidates_pool.values() for c in cs}
            budget, eff = self.budget(st), {n.id: n for n in self.needs(st)}
            ps, pe, show = deadlines.project_span(st.card, st.overrides.shift_days)
            span = (ps, max(x for x in (pe, show) if x) if (pe or show) else None)
            team = []
            for n in st.card.needs:
                pid, bk = t.assignments[n.id], t.backups.get(n.id)
                c, p = cand[n.id, pid], prs[pid]
                fee = t.cost_of(n.id, c.estimated_cost)
                pv = self.practitioner_view(p, lang)
                team.append({"need_id": n.id, "role": agents.need_text(n, lang)["role"], "phase": n.phase,
                             "window": [str(eff[n.id].phase_window[0]), str(eff[n.id].phase_window[1])],
                             "pinned": n.id in pins, "external": pid in st.custom_prs,
                             "custom_role": n.custom, "entity_type": p.entity_kind,
                             "entity_label": agents.entity_label(p.entity_type, lang) or None,
                             "practitioner": {"id": p.id, "name": pv["name"], "city": pv["city"], "type": p.type,
                                              "entity_type": p.entity_kind,
                                              "services": [L(x) for x in p.services],
                                              "gender": p.gender, "specialties": pv["specialties"],
                                              "sectors": p.sectors, "remote_ok": p.remote_ok,
                                              "works_count": len(p.past_works),
                                              "since": min((w.year for w in p.past_works), default=None),
                                              "past_works": pv["past_works"],
                                              "is_rising_talent": p.is_rising_talent,
                                              "verified_license": p.verified_license,
                                              "contact": pv["contact"]},
                             "budget_share": round(fee / budget, 4) if budget else None,
                             "availability": self._availability(p, eff[n.id].phase_window, span),
                             "location": {**(loc := self._location(p, st.card.city.value, n.id in t.out_of_scope)),
                                          "city": L(loc["city"])},
                             "estimated_cost": fee, "base_cost": c.estimated_cost,
                             "out_of_scope": {**(o := t.out_of_scope[n.id].model_dump()),
                                              "member_city": L(o["member_city"]), "project_city": L(o["project_city"])}
                                             if n.id in t.out_of_scope else None,
                             "score": c.score,
                             "score_breakdown": c.score_breakdown.model_dump(),
                             "explanation": st.explanations.get(n.id, ""),
                             "backup": {"id": bk, "name": L(prs[bk].name),
                                        "estimated_cost": cand[n.id, bk].estimated_cost} if bk else None})
            out.update(team=team, total_cost=t.total_cost, notes=t.notes, idea=st.idea, style_notes=L(st.style_notes),
                       team_composition=agents.team_composition(st.card.needs, st.card.team_mode.value, lang),
                       project_span={"start": str(ps) if ps else None, "end": str(pe) if pe else None,
                                     "show": str(show) if show else None},
                       permits=[L(x) for x in agents.load_playbook(st.card.sector.value).get("permits", [])],
                       timeline=[self._timeline_view(x, lang, st.card.needs) for x in st.timeline], brief=st.brief)
        return out
