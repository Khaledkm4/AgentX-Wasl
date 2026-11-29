"""English UI mode: the session language is persisted and every user-facing string is English (LLM down -> fallbacks)."""
from fastapi.testclient import TestClient

from test_agents_and_api import DownLLM, _stub_search, orch, staged
from wasl import agents
from wasl.i18n import has_ar

SKIP = {"role_ar", "events", "idea", "note_ar", "consultation", "phase_ar", "notes", "ar"}


def arabic_leaks(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in SKIP:
                yield from arabic_leaks(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from arabic_leaks(v, f"{path}[{i}]")
    elif isinstance(x, str) and has_ar(x):
        yield path, x


def test_english_intake_team_report_and_advisor():
    o = orch(DownLLM(), search=_stub_search)
    st = o.start("A short documentary about handicrafts in Al-Ahsa, budget 120k SAR", lang="en")
    assert st.lang == "en" and st.card.sector.value == "film" and st.card.city.value == "الأحساء"
    v = o.view(st)
    assert v["card"]["city"]["value"] == "Al-Ahsa" and not list(arabic_leaks(v))
    assert all(not has_ar(q) for q in [v["question"], *v["quick_replies"]])
    assert st.notices and not any(has_ar(n) for n in st.notices)  # preliminary fund-fit read, in English
    while st.status == "clarifying" and st.pending_field != "style":  # every remaining practical question
        st = o.message(st, "I don't know")
        assert not list(arabic_leaks(o.view(st))), list(arabic_leaks(o.view(st)))[:5]
    assert st.quick_replies == agents.STYLE_REPLIES_EN
    st = o.message(st, "Suggest a style for me")
    assert st.status == "needs_review" and not has_ar(st.style_rationale)
    st = o.build_team(st)
    assert st.status == "built"
    v = o.view(st)
    assert not list(arabic_leaks(v)), list(arabic_leaks(v))[:5]
    assert v["brief"].startswith("Project brief") and "Team:" in v["brief"]
    st = o.message(st, "How should I split the budget?")
    assert "SAR" in st.consultation[-1]["text"] and not has_ar(st.consultation[-1]["text"])
    assert st.advisor_quick_replies == [] or all(not has_ar(q) for q in st.advisor_quick_replies)

    # toggle back to Arabic: explanations/brief regenerate in Arabic, then English again from cache
    o.set_lang(st, "ar")
    va = o.view(st)
    assert "الفريق:" in va["brief"] and all(has_ar(m["explanation"]) for m in va["team"])
    o.set_lang(st, "en")
    assert not list(arabic_leaks(o.view(st)))


def test_english_quick_replies_parse_and_relocalize():
    o = orch(DownLLM(), search=_stub_search)
    st = o.start("A heritage exhibition pavilion", lang="en")
    assert st.pending_field == "budget" and st.quick_replies[0].startswith("Use the suggestion (SAR ")
    assert f"SAR {st.budget_estimate['recommended']:,}" in st.question and not has_ar(st.question)
    o.set_lang(st, "ar")  # the estimate question re-asks in Arabic, then back
    assert "ريال" in st.question and st.quick_replies[0].startswith("أعتمد المقترح")
    o.set_lang(st, "en")
    st = o.message(st, "Around 100k")
    assert st.card.budget.value == 100000 and st.pending_field == "funding"
    assert st.quick_replies == [agents.FUNDING_REQ_EN, agents.FUNDING_NO_EN] and not has_ar(st.question)
    st = o.message(st, agents.FUNDING_NO_EN)
    assert st.card.funding.value == "not_needed" and st.notices == [agents.FUNDING_ACK_EN["not_needed"]]
    assert st.pending_field == "city"
    o.set_lang(st, "ar")
    assert st.question == agents.QUESTIONS["city"][0] and "الرياض" in st.quick_replies
    o.set_lang(st, "en")
    st = o.message(st, "AlUla")
    assert st.card.city.value == "العلا"


def test_english_infeasible_and_api_lang(monkeypatch):
    o = orch(DownLLM(), search=_stub_search)
    st = staged("heritage", budget=20000)
    st.lang = "en"
    st = o.build_team(st)
    v = o.view(st)
    assert st.status == "infeasible" and v["blocking"] and not list(arabic_leaks(v))
    assert v["concessions"][0]["label"].startswith("Increase the budget")

    from wasl import api
    monkeypatch.setenv("WASL_PRELOAD", "0")
    api.app.state.orch = orch(DownLLM(), search=_stub_search)
    try:
        with TestClient(api.app) as c:
            prs = c.get("/api/practitioners?lang=en").json()
            assert prs and not list(arabic_leaks(prs))
            api.SESSIONS["en1"] = staged("film")
            r = c.post("/api/sessions/en1/lang", json={"lang": "en"}).json()
            assert r["lang"] == "en" and api.SESSIONS["en1"].lang == "en"
            r = c.post("/api/sessions/en1/build-team", json={"lang": "en"}).json()
            assert r["status"] == "built" and not list(arabic_leaks(r))
            r = c.post("/api/sessions/en1/what-if", json={"budget": 200000, "lang": "ar"}).json()
            assert r["lang"] == "ar" and "الفريق:" in r["brief"]
    finally:
        api.SESSIONS.pop("en1", None)
        api.app.state.orch = None


class ArabicLLM:
    """A live model that ignores the English rule: every user-facing text it writes is Arabic, and it invents a phase
    outside the playbook. English mode must still be 100% English (chat, needs tree, final report)."""
    enabled = True

    def structured(self, system, user, schema, fast=False):
        import json
        from wasl.agents import (AdvisorOut, ClarifierOut, ExplainOut, FitOut, NeedDraft, RequirementsOut, StyleOut,
                                 heuristic_extract, load_playbook)
        d = json.loads(user)
        if schema is FitOut:
            return FitOut(verdict="fit", cdf_sector="الأفلام", message="فكرتك مناسبة مبدئياً للصندوق الثقافي")
        if schema is ClarifierOut:
            return ClarifierOut(extracted=heuristic_extract(d["latest_message"]), ask_field=d["ask_field"],
                                question="وش المدينة؟", quick_replies=["الرياض", "جدة"])
        if schema is StyleOut:
            return StyleOut(style="وثائقي هادئ", rationale="إضاءة طبيعية")
        if schema is RequirementsOut:
            roles = load_playbook(d["card"]["sector"]["value"])["typical_roles"][:3]
            return RequirementsOut(needs=[NeedDraft(role=r["role"], reason="سبب عربي", consequence_if_ignored="عاقبة",
                                                    phase="مرحلة مخترعة" if i == 0 else r["phase"], mentioned=i > 0)
                                          for i, r in enumerate(roles)])
        if schema is ExplainOut:
            return ExplainOut(explanations={m["need_id"]: "مناسب للدور" for m in d["members"]}, brief_intro="مقدمة عربية")
        if schema is AdvisorOut:
            return AdvisorOut(answer="قسّم الميزانية على الأدوار", quick_replies=["وش بعد؟"])
        raise AssertionError(schema)


def test_english_mode_with_a_live_llm_that_answers_in_arabic(monkeypatch):
    """lang="en" end to end through the API: every chat reply (incl. after quick-reply chips), every needs-tree label
    and the whole final-report payload are English even when the model writes Arabic."""
    from wasl import api
    PHASE_KEYS = set(agents.PHASES_EN)  # the keys app.js translates (PHASES map)
    monkeypatch.setenv("WASL_PRELOAD", "0")
    api.app.state.orch = orch(ArabicLLM(), search=_stub_search)
    try:
        with TestClient(api.app) as c:
            assert "en" in c.get("/api/health").json()["langs"]  # lets the UI detect an outdated backend
            r = c.post("/api/sessions", json={"idea": "A documentary film about pottery in Al-Ahsa from 2027-02-01 to "
                                                      "2027-05-01", "lang": "en"}).json()
            sid, chat = r["session_id"], []
            while r["status"] == "clarifying":  # always click the first quick-reply chip, like a user would
                chat += [*r["notices"], r["question"], *r["quick_replies"], r["style_rationale"]]
                assert r["quick_replies"], r["question"]
                r = c.post(f"/api/sessions/{sid}/message", json={"text": r["quick_replies"][0], "lang": "en"}).json()
            chat += [*r["notices"], r["style_rationale"]]
            assert r["status"] == "needs_review" and all(x is None or not has_ar(x) for x in chat), chat

            # needs tree: role / reason / consequence in English, phases are known playbook phase keys
            assert r["needs"] and not list(arabic_leaks(r["needs"]))
            assert {n["phase"] for n in r["needs"]} <= PHASE_KEYS
            assert not has_ar(r["card"]["city"]["value"])

            r = c.post(f"/api/sessions/{sid}/build-team", json={"lang": "en"}).json()
            assert r["status"] == "built" and not list(arabic_leaks(r)), list(arabic_leaks(r))[:5]
            # the final report reads these: card, team roles/members/explanations, budget split, timeline, deadlines
            assert all(m["role"] and m["explanation"] and not has_ar(m["role"] + m["explanation"]) for m in r["team"])
            assert all(not has_ar(" ".join(t["roles"] + t["members"])) for t in r["timeline"])
            assert all(not has_ar(a["en"]) for a in r["deadlines"]) and not has_ar(" ".join(r["permits"]))
            assert r["brief"].startswith("Project brief") and not has_ar(r["brief"])
            assert not has_ar(" ".join(r["check"]["issues"]))

            r = c.post(f"/api/sessions/{sid}/message", json={"text": "How should I split the budget?", "lang": "en"}).json()
            assert not has_ar(r["consultation"][-1]["text"]) and not any(has_ar(q) for q in r["advisor_quick_replies"])
    finally:
        api.app.state.orch = None
