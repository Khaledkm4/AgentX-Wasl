"""Team composition (individuals + sector agency vs one full-service company) and custom "Other" roles for external
members, in Arabic and English. LLM down -> deterministic fallbacks; retrieval stubbed unless marked e2e."""
import pytest
from fastapi.testclient import TestClient

from test_agents_and_api import DownLLM, _stub_search, orch
from test_english_mode import arabic_leaks
from wasl import agents
from wasl.i18n import has_ar
from wasl.orchestrator import FlowError, Pin, SessionState
from wasl.samples import CASES
from wasl.schemas import TrackedField

CASTING, MODELING = {"a01", "a02"}, {"a03", "a04"}
FULL = {"film": {"c01", "c02"}, "fashion": {"c03", "c04"}, "heritage": {"c05", "c06"}}


def staged_mode(case: str, mode: str, budget: int | None = None) -> SessionState:
    card = CASES[case].model_copy(deep=True)
    card.team_mode = TrackedField(value=mode, status="known")
    if budget is not None:
        card.budget.value = budget
    card.needs = agents.apply_team_mode(card.needs, card, agents.load_playbook(case))
    return SessionState(id="tm", idea="مشروع تجريبي", card=card, status="needs_review")


def member(v: dict, nid: str) -> dict:
    return next(m for m in v["team"] if m["need_id"] == nid)


# ---------------------------------------------------------------- intake question (AR + EN)
@pytest.mark.parametrize("lang", ["ar", "en"])
def test_team_mode_question_asked_before_style_and_parsed(lang):
    o = orch(DownLLM(), search=_stub_search)
    idea = ("فيلم وثائقي عن الحرف في الأحساء بميزانية 150 ألف ريال من 2027-01-10 إلى 2027-03-25" if lang == "ar" else
            "A documentary about crafts in Al-Ahsa, budget 150k SAR, from 2027-01-10 to 2027-03-25")
    st = o.start(idea, lang=lang)
    st = o.message(st, agents.FUNDING_NO if lang == "ar" else agents.FUNDING_NO_EN)
    q, chips = agents.team_mode_prompt(lang)
    assert st.pending_field == "team_mode" and st.question == q and st.quick_replies == chips
    if lang == "ar":
        assert q == "هل تفضل تكوين الفريق من أفراد مستقلين أم التعاقد مع شركة كاملة؟"
        assert chips == ["أفراد", "شركة كاملة", "ما يفرق / اقترح لي"]
    else:
        assert q == "Would you prefer building the team with independent individuals or hiring a full-service company?"
        assert not any(has_ar(x) for x in [q, *chips])
    st = o.message(st, chips[0])  # individuals
    assert st.card.team_mode.value == "individuals" and st.card.team_mode.status == "known"
    assert st.pending_field == "style" and st.notices and (lang == "ar" or not has_ar(st.notices[0]))
    assert ("شركة ممثلين" if lang == "ar" else "casting agency") in st.notices[0]
    st = o.message(st, agents.NO_STYLE if lang == "ar" else agents.NO_STYLE_EN)
    assert st.status == "needs_review"
    agency = [n for n in st.card.needs if n.entity_type]
    assert [(n.role, n.entity_type, n.phase) for n in agency] == [("شركة ممثلين", "specialized_agency", "pre_production")]
    v = o.view(st)
    assert v["card"]["team_mode"]["value"] == "individuals"
    assert v["card"]["team_mode"]["label"] == ("أفراد مستقلون" if lang == "ar" else "Independent individuals")
    if lang == "en":
        assert "Casting Agency" in [n["role"] for n in v["needs"]] and not list(arabic_leaks(v))


def test_team_mode_values_relocalize_and_unsure():
    assert agents.team_mode_value("أفراد") == "individuals" and agents.team_mode_value("Individuals") == "individuals"
    assert agents.team_mode_value("شركة كاملة") == "company" and agents.team_mode_value("Full-service company") == "company"
    assert agents.team_mode_value("ما يفرق / اقترح لي") == "hybrid"
    assert agents.team_mode_value("No preference / suggest") == "hybrid"
    o = orch(DownLLM(), search=_stub_search)
    st = o.message(o.start("عرض أزياء في الرياض بميزانية 150 ألف ريال من 2027-02-01 إلى 2027-04-20"), agents.FUNDING_NO)
    assert st.pending_field == "team_mode"
    o.set_lang(st, "en")
    assert st.quick_replies == [agents.TM_INDIVIDUALS_EN, agents.TM_COMPANY_EN, agents.TM_ANY_EN]
    st = o.message(st, "hmm")  # unclear -> mixed default, marked assumed; fashion -> modeling agency
    assert st.card.team_mode.value == "hybrid" and st.card.team_mode.status == "assumed"
    st = o.message(st, agents.NO_STYLE_EN)
    assert [n.role for n in st.card.needs if n.entity_type] == ["شركة مودلز"]


# ---------------------------------------------------------------- individuals + specialized agency
@pytest.mark.parametrize("case,agency_ids,label_en", [("film", CASTING, "Casting Agency"),
                                                       ("fashion", MODELING, "Modeling Agency")])
def test_individuals_mode_includes_the_sector_agency(case, agency_ids, label_en):
    o = orch(DownLLM(), search=_stub_search)
    st = o.build_team(staged_mode(case, "individuals", budget=250000))
    assert st.status == "built" and st.check["ok"], st.check
    v = o.view(st)
    ag = member(v, "ag1")
    assert ag["practitioner"]["id"] in agency_ids and ag["entity_type"] == "specialized_agency"
    assert ag["entity_label"] == "شركة متخصصة" and ag["practitioner"]["contact"]["company"]["phone"]
    assert ag["budget_share"] and ag["practitioner"]["contact"]["company"]["website"].startswith("https://")
    individuals = [m for m in v["team"] if m["need_id"] != "ag1"]
    assert individuals and all(m["entity_type"] in ("individual", "company") for m in individuals)
    assert all(m["practitioner"]["id"] not in agency_ids | FULL[case] for m in individuals)
    assert "تكوين الفريق: أفراد مستقلون" in st.brief and "[شركة متخصصة]" in st.brief and "شركة متخصصة" in st.explanations["ag1"]
    assert any(n.startswith("specialized agency:") for n in st.result.team.notes)
    o.set_lang(st, "en")
    v = o.view(st)
    ag = member(v, "ag1")
    assert ag["role"] == label_en and ag["entity_label"] == "Specialized Agency" and not has_ar(ag["practitioner"]["name"])
    assert "Team setup: Independent individuals" in v["brief"] and "[Specialized Agency]" in v["brief"]
    assert "specialized agency" in ag["explanation"] and not list(arabic_leaks(v))


# ---------------------------------------------------------------- one full-service company
@pytest.mark.parametrize("case", ["film", "fashion", "heritage"])
def test_company_mode_matches_one_full_service_company(case):
    o = orch(DownLLM(), search=_stub_search)
    st = staged_mode(case, "company", budget=160000)
    assert [(n.role, n.entity_type, n.phase) for n in st.card.needs] == [("شركة تنفيذ كاملة", "full_company", "full_project")]
    assert all(r in st.card.needs[0].reason for r in [n.role for n in CASES[case].needs])  # scope = drafted roles
    st = o.build_team(st)
    assert st.status == "built" and st.check["ok"], st.check
    v = o.view(st)
    (m,) = v["team"]
    assert m["practitioner"]["id"] in FULL[case] and m["entity_label"] == "شركة تنفيذ كاملة"
    assert m["practitioner"]["services"] and m["practitioner"]["past_works"] and m["practitioner"]["contact"]["email"]
    assert m["backup"] and m["backup"]["id"] in FULL[case] - {m["practitioner"]["id"]}
    assert "تكوين الفريق: شركة تنفيذ كاملة" in st.brief and "تواصل:" in st.brief
    assert "شركة تنفيذ كاملة" in st.explanations["fc1"] and st.timeline[0].phase_ar == "كامل المشروع"
    o.set_lang(st, "en")
    v = o.view(st)
    assert v["team"][0]["role"] == "Full-Service Company" and v["team"][0]["entity_label"] == "Full-Service Company"
    assert "Team setup: Full-service company" in v["brief"] and "full-service company" in v["team"][0]["explanation"]
    assert v["card"]["team_mode"]["label"] == "Full-service company" and not list(arabic_leaks(v))


def test_advisor_explains_team_composition_ar_en():
    o = orch(DownLLM(), search=_stub_search)
    st = o.build_team(staged_mode("film", "individuals", budget=250000))
    st = o.consult(st, "مين في الفريق؟ وليش فيه شركة؟")
    ans = st.consultation[-1]["text"]
    assert "تكوين الفريق" in ans and "شركة ممثلين" in ans and "شركة متخصصة" in ans
    o.set_lang(st, "en")
    st = o.consult(st, "Who is on the team and why an agency?")
    ans = st.consultation[-1]["text"]
    assert "Team setup" in ans and "Casting Agency" in ans and not has_ar(ans)
    ctx = o.advisor_context(st)
    assert ctx["team_mode"] == "individuals" and "specialized agency" in ctx["team_composition"]


@pytest.mark.e2e
def test_real_retrieval_routes_entities_to_their_roles():
    o = orch(DownLLM())
    st = o.build_team(staged_mode("film", "individuals", budget=200000))
    pool = st.candidates_pool
    assert pool["ag1"] and {c.practitioner_id for c in pool["ag1"]} <= CASTING
    assert not any(c.practitioner_id[0] in "ac" for nid, cs in pool.items() if nid != "ag1" for c in cs)
    assert st.status == "built" and st.result.team.assignments["ag1"] in CASTING
    st = o.build_team(staged_mode("fashion", "company", budget=160000))
    assert {c.practitioner_id for c in st.candidates_pool["fc1"]} <= FULL["fashion"]
    assert st.status == "built" and st.result.team.assignments["fc1"] in FULL["fashion"]


# ---------------------------------------------------------------- custom "Other" role for an external member
def test_custom_role_external_member_in_team_budget_and_report():
    o = orch(DownLLM(), search=_stub_search)
    st = staged_mode("film", "individuals", budget=250000)
    pin = Pin(need_id="xk1", name="سلمى العمري", estimated_cost=6000, role="مصممة ملصقات الفيلم")
    st = o.build_team(st, pins=[pin])
    assert st.status == "built" and st.check["ok"], st.check
    n = next(n for n in st.card.needs if n.id == "xk1")
    assert n.custom and n.role == "مصممة ملصقات الفيلم" and n.phase == "full_project"
    v = o.view(st)
    m = member(v, "xk1")
    assert m["role"] == "مصممة ملصقات الفيلم" and m["custom_role"] and m["external"] and m["pinned"]
    assert m["practitioner"]["name"] == "سلمى العمري" and m["estimated_cost"] == 6000
    assert m["budget_share"] == round(6000 / v["budget"], 4)
    assert v["total_cost"] == sum(x["estimated_cost"] for x in v["team"])
    assert "- مصممة ملصقات الفيلم: سلمى العمري (~6,000 ريال" in st.brief and "[دور مخصص]" in st.brief
    assert "الدور المخصص" in st.explanations["xk1"] and v["pins"][0]["role"] == "مصممة ملصقات الفيلم"
    assert "مصممة ملصقات الفيلم" in v["team_composition"]
    o.set_lang(st, "en")
    v = o.view(st)
    m = member(v, "xk1")
    assert m["role"] == "مصممة ملصقات الفيلم"  # the owner's own wording is kept as typed
    assert "[custom role]" in v["brief"] and "custom role" in m["explanation"]
    # removing the pin removes the custom role (and its budget line)
    st = o.what_if(st, pins=[])
    assert "xk1" not in {n.id for n in st.card.needs} and "xk1" not in st.candidates_pool
    assert st.status == "built" and "xk1" not in st.result.team.assignments


def test_custom_role_english_and_validation():
    o = orch(DownLLM(), search=_stub_search)
    st = staged_mode("fashion", "individuals", budget=250000)
    st.lang = "en"
    st = o.build_team(st, pins=[Pin(need_id="xq9", name="Lina Haddad", estimated_cost=4000, role="Stylist")])
    v = o.view(st)
    m = member(v, "xq9")
    assert m["role"] == "Stylist" and m["custom_role"] and "- Stylist: Lina Haddad (~SAR 4,000" in v["brief"]
    assert "Stylist" in v["team_composition"] and not has_ar(m["explanation"])
    with pytest.raises(FlowError):
        o.what_if(st, pins=[Pin(need_id="xq9", name="Lina", role="   ")])  # empty custom role
    with pytest.raises(FlowError):
        o.what_if(st, pins=[Pin(need_id="fa_show", name="Lina", role="Stylist")])  # clashes with a real role


def test_custom_role_via_api_and_frontend_wiring():
    from wasl import api
    api.app.state.orch = orch(DownLLM(), search=_stub_search)
    try:
        with TestClient(api.app) as c:
            st = staged_mode("heritage", "individuals", budget=250000)
            api.SESSIONS[st.id] = st
            body = {"pins": [{"need_id": "xz1", "name": "مها الحربي", "estimated_cost": 3000,
                              "role": "مرشدة سياحية"}]}
            r = c.post(f"/api/sessions/{st.id}/build-team", json=body).json()
            assert r["status"] == "built" and member(r, "xz1")["custom_role"]
            assert member(r, "ag1")["role"] == "شركة نقل وتركيب القطع الفنية"
            assert r["card"]["team_mode"]["label"] == "أفراد مستقلون"
            r = c.post(f"/api/sessions/{st.id}/what-if", json={"pins": [{"need_id": "xz1", "name": "x", "role": ""}]})
            assert r.status_code == 409
            prs = c.get("/api/practitioners?lang=en").json()
            a = next(p for p in prs if p["id"] == "c01")
            assert a["entity_type"] == "full_company" and a["services"] and not has_ar(a["name"] + "".join(a["services"]))
            js = c.get("/static/app.js").text
            assert all(x in js for x in ('other: "غير ذلك"', 'crole: "اكتب اسم الدور المطلوب..."', 'other: "Other"',
                                         'crole: "Enter custom role name..."', "Specialized Agency", "شركة تنفيذ كاملة"))
    finally:
        api.SESSIONS.pop("tm", None)
        api.app.state.orch = None
