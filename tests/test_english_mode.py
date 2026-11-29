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
    st = o.message(st, "I don't know")
    if st.status == "clarifying":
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
    assert st.pending_field == "budget" and st.quick_replies[0] == "Under 50k"
    st = o.message(st, "Around 100k")
    assert st.card.budget.value == 100000 and st.pending_field == "city"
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
