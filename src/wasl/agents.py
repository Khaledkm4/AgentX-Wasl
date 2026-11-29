"""The 4 agents (Clarifier, Requirements, Coordinator, Explainer) + deterministic Final Check.
LLM output is always schema-validated; every agent has a deterministic fallback so the flow never dead-ends."""
import json
import logging
import os
import re
from datetime import date, timedelta
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError

from wasl import config
from wasl.i18n import AR, CITY_EN, EN, has_ar, tr
from wasl.schemas import Candidate, Need, Practitioner, ProjectCard, SolveResult, TrackedField
from wasl.solver import _avail, _loc

log = logging.getLogger("wasl.agents")

SECTORS = {"film": "إنتاج أفلام", "fashion": "أزياء", "heritage": "تراث ومعارض"}
SECTORS_EN = {"film": "film production", "fashion": "fashion", "heritage": "heritage & exhibitions"}
PHASES_AR = {"pre_production": "ما قبل الإنتاج", "production": "الإنتاج", "post_production": "ما بعد الإنتاج",
             "distribution": "التوزيع", "design": "التصميم", "show": "العرض", "marketing": "التسويق",
             "research": "البحث", "build": "التنفيذ", "operation": "التشغيل", "full_project": "كامل المشروع"}
PHASES_EN = {"pre_production": "pre-production", "production": "production", "post_production": "post-production",
             "distribution": "distribution", "design": "design", "show": "show", "marketing": "marketing",
             "research": "research", "build": "build", "operation": "operation", "full_project": "full project"}
CORE = ["sector", "budget", "funding", "city", "deadline"]
ASK_ORDER = ["sector", "budget", "funding", "city", "deadline", "start_date"]
MAX_TURNS = 6  # practical questions only; the idea / fund-fit exchange is not counted
UNSURE = ("ما أدري", "ما ادري", "مدري", "ماادري", "لا أعرف", "لا اعرف", "ما أعرف", "ما اعرف", "مو متأكد",
          "غير متأكد", "مو عارف", "أي شي", "اي شي", "على راحتك", "انت اختار", "أنت اختار",
          "i don't know", "i dont know", "don't know", "dont know", "not sure", "no idea", "unsure", "you choose",
          "up to you", "you decide", "whatever you think")


def lang_of(st) -> str:
    return "en" if getattr(st, "lang", "ar") == "en" else "ar"


def _lang_rule(lang: str) -> str:
    """Appended to every user-facing prompt: English mode must be 100% English."""
    if lang == "en":
        return ("\n\nLANGUAGE: the user interface is ENGLISH. Write every user-facing text field (questions, "
                "quick_replies, answers, explanations, rationales, notes) in clear, friendly English ONLY — no Arabic "
                "words or script at all; transliterate Saudi names and places (e.g. Al-Ahsa, AlUla, Riyadh). Data "
                "fields explicitly documented as Arabic canonical values (e.g. extracted `city`, playbook `role`) "
                "keep their Arabic form.")
    return ""
CITIES = ["الرياض", "جدة", "الأحساء", "الدمام", "الخبر", "العلا", "أبها", "المدينة المنورة", "مكة", "الطائف", "تبوك"]


# no emojis anywhere in the product: every system prompt asks for it, and LLM.structured() enforces it
NO_EMOJI = ("\n\nNEVER use emojis, emoticons, pictographs or decorative symbols (check marks, pins, stars, coloured "
            "shapes) in any text field, in any language. Use plain words and punctuation only.")
# pictographs, dingbats, misc symbols/technical, stars, keycap/emoji selectors (plain arrows are kept)
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\u2139\u20E3\uFE0F]\u200D?")


def strip_emoji(value):
    """Remove emojis from every string inside a str / list / dict, tidying the space they leave behind."""
    if isinstance(value, dict):
        return {k: strip_emoji(v) for k, v in value.items()}
    if isinstance(value, list):
        return [strip_emoji(v) for v in value]
    if not isinstance(value, str) or not _EMOJI.search(value):
        return value
    out = re.sub(r"[ \t]{2,}", " ", _EMOJI.sub("", value))
    return re.sub(r" +(?=[.,!?:;،؟])", "", out).strip()


# ---------------------------------------------------------------- LLM client
class LLMError(RuntimeError):
    pass


def _strip_fences(txt: str) -> str:
    a, b = txt.find("{"), txt.rfind("}")
    return txt[a: b + 1] if a != -1 and b > a else txt


class LLM:
    """Thin OpenAI-compatible client (OpenAI / OpenRouter / Gemini via LLM_BASE_URL)."""

    def __init__(self, api_key=None, base_url=None, model=None, fast_model=None):
        self.api_key = api_key or os.getenv("LLM_API_KEY") or None
        self.base_url = base_url or os.getenv("LLM_BASE_URL") or None
        self.model = model or os.getenv("LLM_MODEL") or "gpt-4o-mini"
        self.fast_model = fast_model or os.getenv("FAST_MODEL") or self.model
        self._client, self._json_mode = None, True
        # Gemini 2.5 Flash "thinks" by default (dynamic budget): 5-20s of hidden reasoning per call, which is
        # pure overhead for our schema-constrained extraction/writing. "none" disables it on the OpenAI-compat
        # endpoint. Override with LLM_REASONING_EFFORT (low|medium|high), or "default" to send nothing.
        self._effort_env = os.getenv("LLM_REASONING_EFFORT")
        self._effort_ok = True  # flips off if the provider rejects the parameter

    def effort_for(self, model: str) -> str | None:
        if not self._effort_ok:
            return None
        eff = self._effort_env if self._effort_env is not None else ("none" if "gemini-2.5-flash" in model else "")
        return None if eff in ("", "default") else eff

    @property
    def _effort(self) -> str | None:
        return self.effort_for(self.model)

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def _call(self, msgs, model):
        if self._client is None:
            if not self.api_key:
                raise LLMError("LLM_API_KEY not set")
            from openai import OpenAI
            self._client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=45, max_retries=1)
        kw = {"response_format": {"type": "json_object"}} if self._json_mode else {}
        eff = self.effort_for(model)
        if eff:
            kw["reasoning_effort"] = eff
        try:
            r = self._client.chat.completions.create(model=model, messages=msgs, temperature=0.3, **kw)
        except Exception as e:
            if self._json_mode and "response_format" in str(e):  # provider without JSON mode
                self._json_mode = False
                return self._call(msgs, model)
            if eff and "reasoning" in str(e).lower():  # provider/model without reasoning control
                log.warning("reasoning_effort=%s rejected; retrying without it", eff)
                self._effort_ok = False
                return self._call(msgs, model)
            raise LLMError(f"{type(e).__name__}: {e}") from e
        return r.choices[0].message.content or ""

    def structured(self, system: str, user: str, schema: type[BaseModel], fast: bool = False) -> BaseModel:
        sys = (f"{system}\n\nReply with ONE JSON object only (no prose, no markdown) matching this JSON schema:\n"
               f"{json.dumps(schema.model_json_schema(), ensure_ascii=False)}")
        msgs = [{"role": "system", "content": sys}, {"role": "user", "content": user}]
        err = None
        for _ in range(2):
            txt = self._call(msgs, self.fast_model if fast else self.model)
            try:
                out = schema.model_validate_json(_strip_fences(txt))
                return schema.model_validate(strip_emoji(out.model_dump()))
            except ValidationError as e:
                err = e
                msgs += [{"role": "assistant", "content": txt},
                         {"role": "user", "content": f"Invalid: {e.errors()[:3]}. Return the corrected JSON only."}]
        raise LLMError(f"schema validation failed: {err}")


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


# ---------------------------------------------------------------- 1. Clarifier
SectorT = Literal["film", "fashion", "heritage"]


class Extracted(BaseModel):
    sector: SectorT | None = None
    secondary_sectors: list[SectorT] = []  # hybrid projects, e.g. عرض أزياء تراثي = fashion + heritage
    stage: str | None = None
    budget: int | None = Field(None, gt=0)
    city: str | None = None
    start_date: date | None = None
    deadline: date | None = None
    show_date: date | None = None  # official show / launch day, only if the user states it
    assumed: list[str] = []  # fields the user explicitly left to us ("ما أدري")


class ClarifierOut(BaseModel):
    extracted: Extracted = Extracted()
    ask_field: str | None = None
    question: str = ""
    quick_replies: list[str] = []


CLARIFIER_SYS = """You are the intake Clarifier for Wasl (وصل), a warm Saudi creative-project team builder.
From the user's latest message (with the project idea, conversation and current project card as context) extract
facts the user stated: sector, stage, budget (integer SAR; "120 ألف" -> 120000), city (Arabic name), start_date,
deadline and show_date (the official show / launch / opening day, only if explicitly stated) as ISO dates (resolve
relative dates against `today`).

SECTORS — understand the project like a seasoned producer would. Sectors: film (أفلام، وثائقي، تصوير مرئي),
fashion (أزياء، عروض أزياء، مجموعات ملابس), heritage (تراث، معارض، متاحف، أجنحة). Many projects are hybrid:
- "عرض أزياء تراثي" / "مجموعة أزياء مستوحاة من السدو" -> sector=fashion, secondary_sectors=[heritage]
- "فيلم وثائقي عن الحرف التراثية" -> sector=film, secondary_sectors=[heritage]
- "معرض لأزياء المناطق" -> sector=heritage, secondary_sectors=[fashion]
- "تغطية سينمائية لعرض أزياء" -> sector=fashion, secondary_sectors=[film]
`sector` is the primary deliverable (what is actually produced: a show -> fashion, a film -> film, an exhibition/
pavilion -> heritage); every other domain the description clearly implies goes in `secondary_sectors`. When the
idea already implies a sector (even indirectly), set it — NEVER ask the user to choose a sector, and never make
them pick one of two sectors their description already combines. The user may write in Arabic or English;
`city` is always the Arabic city name (Riyadh -> الرياض, Al-Ahsa -> الأحساء, AlUla -> العلا, Jeddah -> جدة).

Never invent values for budget, city or dates: leave them null if not stated. If the user says they don't know
about a field, list it in `assumed`.

Then write exactly ONE short, specific question in warm, natural Saudi Arabic (e.g. "حلو! ..." / "تمام، ...")
— or in friendly English when `lang` is "en" —
for `ask_field` (the field given to you) — only genuinely missing practical constraints (city, budget, timeline,
scale) are worth asking. Acknowledge the hybrid nature in a few words when relevant (e.g. "فكرة حلوة تجمع
الأزياء والتراث!"), then ask about that single field only; never ask two separate things. Give 2-4 short
quick_replies that answer the field directly (include "ما أدري" / "I don't know" when sensible), in the same
language as the question. When `lang` is "ar": no English. When `lang` is "en": no Arabic. No lists, no repeated
greetings.""" + NO_EMOJI


def is_unsure(text: str) -> bool:
    t = text.strip().lower().replace("’", "'")
    return any(u in t for u in UNSURE)


def _norm_digits(s: str) -> str:
    return s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")).replace("٬", ",")


def heuristic_extract(text: str) -> Extracted:
    """Keyword/regex extraction: LLM-free fallback and quick-reply parser."""
    t = _norm_digits(text)
    out = Extracted()
    kw = {"film": ("فيلم", "وثائقي", "سينما", "تصوير", "إنتاج مرئي", "film", "documentary", "movie", "cinema"),
          "fashion": ("أزياء", "ازياء", "موضة", "مجموعة ملابس", "fashion", "runway", "catwalk", "clothing collection"),
          "heritage": ("معرض", "تراث", "متحف", "جناح", "exhibition", "heritage", "museum", "pavilion", "exhibit")}
    low = t.lower()
    hits = [sec for sec, words in kw.items() if any(w in low for w in words)]
    if hits:
        # the produced artefact is primary (a show is fashion even when "تراثي"); the rest are secondary
        primary = next(s for s in ("fashion", "film", "heritage") if s in hits)
        out.sector, out.secondary_sectors = primary, [s for s in hits if s != primary]
    out.city = next((c for c in CITIES if c in t), None) or next(
        (ar for en, ar in CITY_EN.items() if re.search(rf"\b{re.escape(en)}\b", low)), None)
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", t)
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(ألف|الف|k|K|thousand|Thousand)?\s*(ريال|SAR|sar|riyals?)?",
                         re.sub(r"\d{4}-\d{2}-\d{2}", "", t)):
        v = float(m.group(1).replace(",", ""))
        if m.group(2) or m.group(3) or v >= 1000:
            out.budget = int(v * 1000 if m.group(2) else v)
            break
    if dates:
        ds = [date.fromisoformat(d) for d in dates]
        out.deadline = max(ds)
        if len(ds) > 1:
            out.start_date = min(ds)
    return out


QUESTIONS = {
    "sector": ("حلو! عشان أفهمك صح، مشروعك أقرب لأي مجال؟", ["فيلم / إنتاج مرئي", "عرض أزياء", "معرض تراثي"]),
    "budget": ("تمام، كم الميزانية التقريبية اللي في بالك بالريال؟", ["أقل من 50 ألف", "حوالي 100 ألف", "150 ألف أو أكثر", "ما أدري"]),
    "city": ("ممتاز، وين ناوي تنفذ المشروع؟ (المدينة تفرق في اختيار الفريق)", ["الرياض", "جدة", "الأحساء", "العلا"]),
    "deadline": ("طيب، متى تبي المشروع يكون جاهز ويطلع للناس؟", ["خلال شهرين", "خلال 3 أشهر", "خلال 6 أشهر", "ما أدري"]),
    "start_date": ("ومتى تقدر تبدأ الشغل فعلياً؟", ["الشهر الجاي", "بعد شهرين", "ما أدري"]),
}


QUESTIONS_EN = {
    "sector": ("Great! To get it right, which field is your project closest to?", ["Film / video production", "Fashion show", "Heritage exhibition"]),
    "budget": ("Got it — roughly what budget do you have in mind, in SAR?", ["Under 50k", "Around 100k", "150k or more", "I don't know"]),
    "city": ("Perfect — which city will the project take place in? (The city shapes the team.)", ["Riyadh", "Jeddah", "Al-Ahsa", "AlUla"]),
    "deadline": ("And when do you want the project ready and out to the public?", ["Within 2 months", "Within 3 months", "Within 6 months", "I don't know"]),
    "start_date": ("When can you actually start the work?", ["Next month", "In two months", "I don't know"]),
}


def question_for(field: str, lang: str) -> tuple[str, list[str]]:
    q, opts = (QUESTIONS_EN if lang == "en" else QUESTIONS)[field]
    return q, list(opts)


def _quick_value(field: str, text: str, card: ProjectCard, today: date):
    t = text.strip()
    start = card.start_date.value or today + timedelta(30)
    table = {
        "sector": {"فيلم / إنتاج مرئي": "film", "عرض أزياء": "fashion", "معرض تراثي": "heritage",
                   "film / video production": "film", "fashion show": "fashion", "heritage exhibition": "heritage"},
        "budget": {"أقل من 50 ألف": 40000, "حوالي 100 ألف": 100000, "150 ألف أو أكثر": 150000,
                   "under 50k": 40000, "around 100k": 100000, "150k or more": 150000},
        "deadline": {"خلال شهرين": start + timedelta(60), "خلال 3 أشهر": start + timedelta(90),
                     "خلال 6 أشهر": start + timedelta(180), "within 2 months": start + timedelta(60),
                     "within 3 months": start + timedelta(90), "within 6 months": start + timedelta(180)},
        "start_date": {"الشهر الجاي": today + timedelta(30), "بعد شهرين": today + timedelta(60),
                       "next month": today + timedelta(30), "in two months": today + timedelta(60)},
    }
    if field == "city":
        if t in CITIES:
            return t
        return CITY_EN.get(t.lower())
    tab = table.get(field, {})
    return tab.get(t, tab.get(t.lower()))


def default_for(field: str, card: ProjectCard, idea: str, today: date, est: dict | None = None):
    start = card.start_date.value or today + timedelta(30)
    if field == "budget" and est:
        return est["recommended"]
    if field == "funding":
        return "undecided"
    if field == "sector":
        return heuristic_extract(idea).sector or "film"
    if field == "budget":
        return 100000
    if field == "city":
        return heuristic_extract(idea).city or "الرياض"
    if field == "deadline":
        return start + timedelta(90)
    if field == "start_date":
        dl = card.deadline.value
        return max(today + timedelta(7), dl - timedelta(60)) if dl and dl - start < timedelta(21) else start
    if field == "stage":
        return "planning"


def _set(card: ProjectCard, field: str, value, status: str):
    setattr(card, field, type(getattr(card, field))(value=value, status=status))


def _merge(card: ProjectCard, ex: Extracted):
    for f in ["sector", "stage", "budget", "city", "start_date", "deadline", "show_date"]:
        v = getattr(ex, f)
        if v is not None:
            _set(card, f, v, "assumed" if f in ex.assumed else "known")
    if ex.secondary_sectors:
        card.secondary_sectors = sorted(set(card.secondary_sectors) | set(ex.secondary_sectors))
    card.secondary_sectors = [s for s in card.secondary_sectors if s != card.sector.value]


# ---------------------------------------------------------------- 1b. final intake step: work style / vibe
STYLE_FIELD = "style"
STYLE_QUESTION = ("سؤال أخير: كيف تبي طابع العمل حقك؟ مثلاً: تراثي أصيل، عصري بلمسة تراثية، فخم، أو شبابي — "
                  "اختر من الأزرار أو اكتب الطابع اللي في بالك.")
NO_STYLE, SUGGEST_STYLE = "ما فيه طابع معين", "اقترح لي طابع مناسب"
STYLE_REPLIES = ["تراثي أصيل", "عصري بلمسة تراثية", "فخم", "شبابي", NO_STYLE, "ما أدري", SUGGEST_STYLE]
NO_STYLE_VALUE = "بدون طابع محدد"
STYLE_QUESTION_EN = ("One last question: what style do you want for the work? e.g. authentic heritage, modern with a "
                     "heritage touch, luxurious or youthful — pick a button or type the style you have in mind.")
NO_STYLE_EN, SUGGEST_STYLE_EN = "No specific style", "Suggest a style for me"
STYLE_REPLIES_EN = ["Authentic heritage", "Modern with a heritage touch", "Luxurious", "Youthful", NO_STYLE_EN,
                    "I don't know", SUGGEST_STYLE_EN]


def style_prompt(lang: str) -> tuple[str, list[str]]:
    return (STYLE_QUESTION_EN, list(STYLE_REPLIES_EN)) if lang == "en" else (STYLE_QUESTION, list(STYLE_REPLIES))


class StyleOut(BaseModel):
    style: str = Field(min_length=2, max_length=80)  # short label, e.g. "عصري بلمسة تراثية" (English in "en" mode)
    rationale: str = ""                              # 1-2 sentences tailored to the project


STYLE_SYS = """You are the creative director of Wasl (وصل). The entrepreneur asked you to propose a work style /
creative direction for their Saudi cultural project. From the idea, sector(s), city and budget, propose ONE tailored
style: `style` is a short Arabic label (2-6 words, e.g. "عصري بلمسة تراثية", "وثائقي سينمائي هادئ"), `rationale` is
1-2 warm Saudi-Arabic sentences explaining the direction concretely (palette, materials, mood, references to the
project itself). Never invent people or facts. If `lang` is "en", write both `style` and `rationale` in English
only (no Arabic).""" + NO_EMOJI

_STYLE_FALLBACK = {
    "film": ("وثائقي سينمائي هادئ بإضاءة طبيعية",
             "تصوير قريب من الناس بإضاءة طبيعية وإيقاع مونتاج هادئ، بألوان ترابية دافئة تخلي القصة هي البطل."),
    "fashion": ("عصري بلمسة تراثية",
                "قصّات معاصرة نظيفة مع نقوش وخامات مستوحاة من التراث السعودي (كالسدو والتطريز اليدوي)، ومنصة بإضاءة دافئة تبرز الألوان."),
    "heritage": ("تراثي أصيل بعرض متحفي حديث",
                 "خامات محلية كالحجر والخشب والطين بألوان صحراوية، مع لوحات ثنائية اللغة وإضاءة متحفية مركّزة على القطع."),
}
_STYLE_FALLBACK_EN = {
    "film": ("Calm cinematic documentary in natural light",
             "Intimate filming close to the people, natural light and a calm editing rhythm, in warm earthy tones "
             "that keep the story centre stage."),
    "fashion": ("Modern with a heritage touch",
                "Clean contemporary cuts with patterns and fabrics inspired by Saudi heritage (such as Sadu and hand "
                "embroidery), on a warmly lit runway that brings out the colours."),
    "heritage": ("Authentic heritage with modern museum display",
                 "Local materials such as stone, wood and clay in desert tones, with bilingual panels and focused "
                 "museum lighting on the artefacts."),
}


def suggest_style(llm, st) -> StyleOut:
    c, lang = st.card, lang_of(st)
    try:
        out = llm.structured(STYLE_SYS + _lang_rule(lang), _j({
            "project_idea": st.idea, "sector": c.sector.value, "secondary_sectors": c.secondary_sectors,
            "city": c.city.value, "budget": c.budget.value, "lang": lang}), StyleOut, fast=True)
        if out.style.strip() and (lang != "en" or not has_ar(out.style + out.rationale)):
            return out
        raise LLMError("empty style" if not out.style.strip() else "style not in English")
    except Exception as e:  # any provider/stub failure -> grounded per-sector proposal
        log.warning("style suggestion LLM failed, using sector default: %s", e)
    fb = _STYLE_FALLBACK_EN if lang == "en" else _STYLE_FALLBACK
    style, why = fb.get(c.sector.value or "", fb["heritage"])
    if "heritage" in c.secondary_sectors and "تراث" not in style and "heritage" not in style.lower():
        style += " with a heritage spirit" if lang == "en" else " بروح تراثية"
    return StyleOut(style=style, rationale=why)


def _style_turn(llm, st, message: str):
    t, card, low = message.strip(), st.card, message.strip().lower()
    if t in (NO_STYLE, NO_STYLE_EN) or "ما فيه طابع" in t or "بدون طابع" in t or "no specific style" in low \
            or low in ("none", "no style"):
        _set(card, "style", NO_STYLE_VALUE, "known")
        st.style_rationale = ""
    elif t in (SUGGEST_STYLE, SUGGEST_STYLE_EN) or "اقترح" in t or "suggest" in low or is_unsure(t):
        sug = suggest_style(llm, st)
        _set(card, "style", sug.style.strip(), "assumed")
        if lang_of(st) == "en":
            lead = "I suggested the style" if not is_unsure(t) else "No worries! I suggested the style"
            st.style_rationale = f"{lead} “{sug.style.strip()}”. {sug.rationale.strip()}".strip()
        else:
            lead = "اقترحت لك طابع" if not is_unsure(t) else "ولا يهمك! اقترحت لك طابع"
            st.style_rationale = f"{lead} «{sug.style.strip()}». {sug.rationale.strip()}".strip()
    else:  # an English style chip maps back onto its canonical Arabic label (rendered per language)
        canon = AR.get(low)
        _set(card, "style", (canon if canon in STYLE_REPLIES else t)[:120], "known")
        st.style_rationale = ""
    if card.style.value != NO_STYLE_VALUE:
        st.style_notes = card.style.value  # feeds Requirements / Explainer / Advisor prompts
    if st.style_rationale:
        st.history.append({"role": "assistant", "text": st.style_rationale})


def _ask_style(st) -> bool:
    q, opts = style_prompt(lang_of(st))
    st.pending_field, st.question, st.quick_replies = STYLE_FIELD, q, opts
    st.history.append({"role": "assistant", "text": q})
    return False


def relocalize_question(st):
    """UI language switched mid-intake: re-ask the pending question in the new language (deterministic text)."""
    f, lang = st.pending_field, lang_of(st)
    if f == STYLE_FIELD:
        st.question, st.quick_replies = style_prompt(lang)
    elif f == "budget" and st.budget_estimate:
        st.question, st.quick_replies = budget_question(st.budget_estimate, lang)
    elif f == TEAM_MODE_FIELD:
        st.question, st.quick_replies = team_mode_prompt(lang)
    elif f in (FIT_FIELD, IDEA_FIELD, FUNDING_FIELD):
        st.question, st.quick_replies = intake_prompt(f, lang)
    elif f in QUESTIONS:
        st.question, st.quick_replies = question_for(f, lang)


# ---------------------------------------------------------------- 1b'. team composition: individuals vs company
TEAM_MODE_FIELD = "team_mode"
TM_INDIVIDUALS, TM_COMPANY, TM_ANY = "أفراد", "شركة كاملة", "ما يفرق / اقترح لي"
TM_INDIVIDUALS_EN, TM_COMPANY_EN, TM_ANY_EN = "Individuals", "Full-service company", "No preference / suggest"
TEAM_MODE_QUESTION = "هل تفضل تكوين الفريق من أفراد مستقلين أم التعاقد مع شركة كاملة؟"
TEAM_MODE_QUESTION_EN = "Would you prefer building the team with independent individuals or hiring a full-service company?"
TEAM_MODE_AR = {"individuals": "أفراد مستقلون", "company": "شركة تنفيذ كاملة", "hybrid": "مزيج: أفراد + شركة متخصصة"}
TEAM_MODE_EN = {"individuals": "Independent individuals", "company": "Full-service company",
                "hybrid": "Mixed: individuals + specialized agency"}
ENTITY_AR = {"specialized_agency": "شركة متخصصة", "full_company": "شركة تنفيذ كاملة"}
ENTITY_EN = {"specialized_agency": "Specialized Agency", "full_company": "Full-Service Company"}
FULL_COMPANY_ROLE = "شركة تنفيذ كاملة"
CUSTOM_REASON, CUSTOM_REASON_EN = "دور مخصص أضافه صاحب المشروع", "A custom role added by the project owner"
# sector -> the specialized agency an individuals team still needs:
# (role, phase, reason, reason_en, consequence, consequence_en)
AGENCIES = {
    "film": ("شركة ممثلين", "pre_production", "توفير الممثلين وتجارب الأداء (الكاستنج) وعقودهم",
             "Supply the cast, run auditions (casting) and handle the actors' contracts",
             "اختيار الممثلين بدون وكالة يطوّل الإنتاج ويرفع مخاطر الانسحاب",
             "Casting without an agency drags out production and raises the risk of drop-outs"),
    "fashion": ("شركة مودلز", "show", "توفير العارضات والعارضين وتجارب القياس وتنظيم دخولهم للمنصة",
                "Supply the runway models, run fittings and manage their running order",
                "العرض بدون وكالة مودلز يعرّضك لنقص العارضات أو عدم انسجام المقاسات",
                "A show without a modeling agency risks missing models or mismatched sizes"),
    "heritage": ("شركة نقل وتركيب القطع الفنية", "build", "نقل القطع التراثية وتغليفها وتركيبها بأمان مع التأمين",
                 "Transport, pack and install the heritage pieces safely, with insurance",
                 "القطع الأثرية تحتاج نقلاً وتأميناً متخصصاً وإلا تعرضت للتلف",
                 "Artefacts need specialist handling and insurance or they risk damage"),
}


def team_mode_prompt(lang: str) -> tuple[str, list[str]]:
    if lang == "en":
        return TEAM_MODE_QUESTION_EN, [TM_INDIVIDUALS_EN, TM_COMPANY_EN, TM_ANY_EN]
    return TEAM_MODE_QUESTION, [TM_INDIVIDUALS, TM_COMPANY, TM_ANY]


def team_mode_value(t: str) -> str | None:
    t, low = t.strip(), t.strip().lower()
    if t in (TM_ANY, TM_ANY_EN) or any(w in t for w in ("ما يفرق", "مايفرق", "اقترح", "مزيج", "الاثنين")) \
            or any(w in low for w in ("no preference", "suggest", "either", "both", "mix", "hybrid", "matter")):
        return "hybrid"
    if t in (TM_COMPANY, TM_COMPANY_EN) or "شركة" in t or any(w in low for w in ("company", "agency", "firm")):
        return "company"
    if t in (TM_INDIVIDUALS, TM_INDIVIDUALS_EN) or any(w in t for w in ("أفراد", "افراد", "مستقل", "فريلانس")) \
            or any(w in low for w in ("individual", "freelanc", "independent")):
        return "individuals"
    return None


def team_mode_ack(mode: str, sector: str | None, lang: str) -> str:
    """One sentence on what the chosen mode means for this sector's team (shown right after the answer)."""
    ag = AGENCIES.get(sector or "")
    if lang == "en":
        if mode == "company":
            return ("Got it: Wasl will match one full-service company that covers the whole project in your sector, "
                    "with its contact details and portfolio.")
        lead = ("Got it: the team will be built from independent individuals" if mode == "individuals" else
                "No problem: I'll build the core team from independent individuals")
        return lead + (f", plus a {tr(ag[0], 'en').lower()} as a specialized agency inside the team, because "
                       f"{SECTORS_EN.get(sector, 'such')} projects need one." if ag else ".")
    if mode == "company":
        return "تمام، بنطابق لك شركة تنفيذ كاملة تغطي المشروع كله في مجالك، مع بيانات تواصلها وأعمالها السابقة."
    lead = "تمام، بنبني الفريق من أفراد مستقلين" if mode == "individuals" else "ولا يهمك، بنبني الفريق الأساسي من أفراد مستقلين"
    return lead + (f"، ونضيف {ag[0]} كشركة متخصصة ضمن الفريق لأن مشاريع {SECTORS.get(sector, '')} تحتاجها."
                   if ag else ".")


def _ask_team_mode(st) -> bool:
    return _ask(st, TEAM_MODE_FIELD, *team_mode_prompt(lang_of(st)))


def _team_mode_turn(st, message: str):
    v = team_mode_value(message)
    picked = v is not None and (v != "hybrid" or message.strip() in (TM_ANY, TM_ANY_EN))
    _set(st.card, TEAM_MODE_FIELD, v or "hybrid", "known" if picked else "assumed")
    _notice(st, team_mode_ack(st.card.team_mode.value, st.card.sector.value, lang_of(st)))


def mode_label(mode: str | None, lang: str) -> str:
    return (TEAM_MODE_EN if lang == "en" else TEAM_MODE_AR).get(mode or "", "")


def entity_label(entity_type: str | None, lang: str) -> str:
    return (ENTITY_EN if lang == "en" else ENTITY_AR).get(entity_type or "", "")


def team_composition(needs: list[Need], mode: str | None, lang: str) -> str:
    """Plain sentence on who makes up the team (used by the brief, the Explainer and the Advisor)."""
    en = lang == "en"
    ag = [need_text(n, lang)["role"] for n in needs if n.entity_type == "specialized_agency"]
    cu = [need_text(n, lang)["role"] for n in needs if n.custom]
    if any(n.entity_type == "full_company" for n in needs):
        s = ("One full-service company delivers the whole project with its own crew" if en
             else "شركة تنفيذ كاملة واحدة تنفذ المشروع كله بطاقمها")
    else:
        ind = sum(1 for n in needs if not n.entity_type and not n.custom)
        s = f"{ind} independent individual(s)" if en else f"{ind} من الأفراد المستقلين"
        if ag:
            s += f" plus a specialized agency ({', '.join(ag)})" if en else f" مع شركة متخصصة ({'، '.join(ag)})"
        if mode == "hybrid":
            s += ("; a single full-service company is also possible if you prefer one contract" if en
                  else "، وتقدر تتعاقد مع شركة تنفيذ كاملة بدلاً منهم إذا تفضّل عقداً واحداً")
    if cu:
        s += f", and custom role(s) you added: {', '.join(cu)}" if en else f"، وأدوار مخصصة أضفتها: {'، '.join(cu)}"
    return s + "."


def apply_team_mode(needs: list[Need], card: ProjectCard, pb: dict) -> list[Need]:
    """company: one full-service company role covering the whole project (its scope lists the drafted roles).
    individuals / hybrid: the individual roles + the sector's specialized agency (casting, modeling, art handling)."""
    mode, sector = card.team_mode.value, card.sector.value
    start, end = card.start_date.value, card.deadline.value
    if mode == "company" and needs:
        roles = [n.role for n in needs]
        return [Need(id="fc1", role=FULL_COMPANY_ROLE, sector=sector, entity_type="full_company",
                     reason="تنفيذ المشروع كاملاً عبر شركة واحدة تغطي: " + "، ".join(roles),
                     reason_en="Deliver the whole project through one company covering: "
                               + ", ".join(need_text(n, "en")["role"] for n in needs),
                     consequence_if_ignored="بدون شركة منفذة تحتاج تتعاقد مع كل فرد على حدة وتدير التنسيق بنفسك",
                     consequence_en="Without a delivery company you contract and coordinate every member yourself",
                     importance=1.0, confidence=0.9, phase="full_project", phase_window=(start, end),
                     remote_ok=True, mentioned=True)]
    ag = AGENCIES.get(sector or "")
    if mode in ("individuals", "hybrid") and ag and not any(n.entity_type for n in needs):
        role, phase, why, why_en, cons, cons_en = ag
        win = next((n.phase_window for n in needs if n.phase == phase), None) or \
            _phase_windows(pb.get("phases") or [phase], start, end).get(phase, (start, end))
        needs = needs + [Need(id="ag1", role=role, sector=sector, entity_type="specialized_agency", reason=why,
                              reason_en=why_en, consequence_if_ignored=cons, consequence_en=cons_en, importance=0.7,
                              confidence=0.85, phase=phase, phase_window=win, remote_ok=True, mentioned=False)]
    return needs


# ---------------------------------------------------------------- 1c. fund fit, budget estimate, funding
FIT_FIELD, IDEA_FIELD, FUNDING_FIELD = "fit", "idea", "funding"
FIT_GO, FIT_REVISE = "نكمل كذا", "أعدّل الفكرة"
FIT_GO_EN, FIT_REVISE_EN = "Continue as is", "Revise the idea"
FIT_QUESTION = "تبي تعدّل الفكرة عشان تقرب من مجالات الصندوق، ولا نكمل عليها كذا؟"
FIT_QUESTION_EN = "Would you like to revise the idea to bring it closer to the fund's sectors, or continue with it as is?"
REVISE_QUESTION = "تمام، اكتب لي فكرتك بعد التعديل."
REVISE_QUESTION_EN = "Sure — type your revised idea below."
FUNDING_REQ, FUNDING_NO = "طلب تمويل", "لا أحتاج تمويل"
FUNDING_REQ_EN, FUNDING_NO_EN = "Request funding", "No funding needed"
FUNDING_QUESTION = "تمام. هل تبي تقدّم طلب تمويل من الصندوق الثقافي لهالمشروع، ولا التمويل متوفر عندك؟"
FUNDING_QUESTION_EN = ("Great. Do you want to apply to the Cultural Development Fund for funding for this project, "
                       "or do you already have the funding?")
FUNDING_ACK = {"requested": "ممتاز، سجّلت إن مشروعك بيحتاج طلب تمويل من الصندوق. بعد ما نبني الفريق أقدر أساعدك تجهز ملف الطلب.",
               "not_needed": "تمام، سجّلت إن التمويل متوفر عندك."}
FUNDING_ACK_EN = {"requested": "Great, I've noted that your project will need a funding request from the fund. Once the "
                               "team is built I can help you prepare the application.",
                  "not_needed": "Got it, I've noted that you already have the funding."}
CDF_SECTORS = ["الأفلام", "الأزياء", "التراث", "المتاحف", "المسرح والفنون الأدائية", "الموسيقى", "الفنون البصرية",
               "الأدب والنشر والترجمة", "المكتبات", "العمارة والتصميم", "فنون الطهي", "المهرجانات والفعاليات الثقافية",
               "اللغة والترجمة", "المواقع الثقافية والأثرية"]
CDF_SECTORS_EN = {"الأفلام": "Film", "الأزياء": "Fashion", "التراث": "Heritage", "المتاحف": "Museums",
                  "المسرح والفنون الأدائية": "Theatre & performing arts", "الموسيقى": "Music",
                  "الفنون البصرية": "Visual arts", "الأدب والنشر والترجمة": "Literature, publishing & translation",
                  "المكتبات": "Libraries", "العمارة والتصميم": "Architecture & design", "فنون الطهي": "Culinary arts",
                  "المهرجانات والفعاليات الثقافية": "Festivals & cultural events", "اللغة والترجمة": "Language & translation",
                  "المواقع الثقافية والأثرية": "Cultural & archaeological sites"}
_CULTURE_KW = {"الموسيقى": ("موسيق", "أغني", "اغني", "عزف", "حفلة", "music", "concert", "song", "band"),
               "المسرح والفنون الأدائية": ("مسرح", "أداء", "رقص", "theatre", "theater", "dance", "performance"),
               "الفنون البصرية": ("لوحات", "رسم", "فن تشكيلي", "نحت", "فنون بصرية", "painting", "sculpture",
                                  "visual art", "gallery"),
               "الأدب والنشر والترجمة": ("كتاب", "رواية", "نشر", "شعر", "ترجمة", "book", "novel", "poetry",
                                         "publishing", "translation"),
               "المكتبات": ("مكتبة", "library"), "العمارة والتصميم": ("عمارة", "معماري", "تصميم داخلي", "architecture",
                                                                  "interior design"),
               "فنون الطهي": ("طبخ", "طهي", "أكلات", "مطبخ", "culinary", "cooking", "cuisine"),
               "المهرجانات والفعاليات الثقافية": ("مهرجان", "فعالية ثقافية", "festival", "cultural event")}


class FitOut(BaseModel):
    verdict: Literal["fit", "partial", "unfit"]
    cdf_sector: str = ""                    # closest cultural sector, Arabic canonical name
    message: str = Field(min_length=5)     # 1-2 warm sentences addressed to the entrepreneur, in the UI language


FIT_SYS = """You screen project ideas for Wasl (وصل), a team builder for projects supported by the Saudi Cultural
Development Fund (الصندوق الثقافي). Judge whether the idea is a CULTURAL project the fund could plausibly support.
The fund's cultural sectors: """ + "، ".join(CDF_SECTORS) + """.
- verdict "fit": clearly a cultural project in one of these sectors.
- "partial": cultural but vague, or mainly commercial with a cultural angle that should be strengthened.
- "unfit": not a cultural project (e.g. a delivery app, a generic restaurant, real estate).
`cdf_sector`: the closest sector name from the list (Arabic, exactly as listed), or "" if none.
`message`: 1-2 short, warm sentences: your preliminary read and why; for partial/unfit, one concrete suggestion that
would bring it closer to the fund. Say it is a preliminary read, not the fund's decision. Never promise funding.
No lists. When `lang` is "ar", write `message` in Saudi Arabic with no English; when `lang` is "en", write it in
English only.""" + NO_EMOJI


def intake_prompt(field: str, lang: str) -> tuple[str, list[str]]:
    """The fixed question + chips of the fund-fit / revised-idea / funding steps, in the UI language."""
    en = lang == "en"
    if field == FIT_FIELD:
        return (FIT_QUESTION_EN, [FIT_REVISE_EN, FIT_GO_EN]) if en else (FIT_QUESTION, [FIT_REVISE, FIT_GO])
    if field == IDEA_FIELD:
        return (REVISE_QUESTION_EN if en else REVISE_QUESTION), []
    return (FUNDING_QUESTION_EN, [FUNDING_REQ_EN, FUNDING_NO_EN]) if en else (FUNDING_QUESTION, [FUNDING_REQ, FUNDING_NO])


def _fit_fallback(idea: str, lang: str) -> FitOut:
    en = lang == "en"
    sec = heuristic_extract(idea).sector
    if sec:
        name = {"film": "الأفلام", "fashion": "الأزياء", "heritage": "التراث"}[sec]
        msg = (f"My preliminary read: your idea falls under the {CDF_SECTORS_EN[name]} sector, one of the sectors the "
               "Cultural Development Fund supports.") if en else \
            f"قراءتي المبدئية: فكرتك تندرج تحت قطاع {name}، وهو من القطاعات اللي يدعمها الصندوق الثقافي."
        return FitOut(verdict="fit", cdf_sector=name, message=msg)
    low = idea.lower()
    other = next((n for n, ws in _CULTURE_KW.items() if any(w in low for w in ws)), None)
    if other:
        msg = (f"My preliminary read: your idea is close to the {CDF_SECTORS_EN[other]} sector, which the fund supports, "
               "but Wasl currently builds teams for film, fashion and heritage, so we'll bring it to the closest of "
               "those.") if en else \
            (f"قراءتي المبدئية: فكرتك قريبة من قطاع {other} اللي يدعمه الصندوق، بس وصل حالياً يبني فرق "
             "الأفلام والأزياء والتراث، فبنقرّبها لأقرب مجال منها.")
        return FitOut(verdict="partial", cdf_sector=other, message=msg)
    msg = ("My preliminary read: the cultural field of the idea isn't clear enough yet, so I'll ask you a few "
           "questions to pin it down.") if en else \
        "قراءتي المبدئية: ما اتضح لي المجال الثقافي للفكرة بشكل كافي، فبسألك كم سؤال عشان نحددها صح."
    return FitOut(verdict="partial", message=msg)


def fit_check(llm, idea: str, lang: str = "ar") -> FitOut:
    try:
        out = llm.structured(FIT_SYS + _lang_rule(lang), _j({"project_idea": idea, "lang": lang}), FitOut, fast=True)
        if not out.message.strip():
            raise LLMError("empty fit message")
        if lang == "en" and has_ar(out.message):
            raise LLMError("fit message not in English")
        return out
    except Exception as e:  # provider/stub failure -> keyword read, never blocks the flow
        log.warning("fit check LLM failed, using keywords: %s", e)
    return _fit_fallback(idea, lang)


def _price_band(role: str, sector: str, prs: dict) -> tuple[float, float]:
    key = role.split()[:2]
    hits = [p for p in prs.values() if sector in p.sectors and p.entity_type in (None, "individual")
            and all(w in " ".join(p.specialties) for w in key)]
    if not hits:
        return 12000.0, 20000.0
    return sum(p.price_min for p in hits) / len(hits), sum(p.price_max for p in hits) / len(hits)


def estimate_budget(card: ProjectCard, prs: dict) -> dict:
    """Grounded expected budget: the playbook's core roles priced at the average fee range of matching practitioners,
    plus ~15% for operations and contingency."""
    sector = card.sector.value or "film"
    roles = [(r["role"], sector) for r in load_playbook(sector).get("typical_roles", []) if r["importance"] >= 0.6]
    for s in card.secondary_sectors:  # hybrid projects usually add one specialist from the other sector
        top = sorted(load_playbook(s).get("typical_roles", []), key=lambda r: -r["importance"])[:1]
        roles += [(r["role"], s) for r in top if r["role"] not in {x for x, _ in roles}]
    lo = hi = 0.0
    for role, sec in roles:
        a, b = _price_band(role, sec, prs or {})
        lo, hi = lo + a, hi + b
    r5 = lambda x: int(max(5000, round(x / 5000) * 5000))  # noqa: E731
    return {"low": r5(lo), "high": r5(hi), "recommended": r5((lo + hi) / 2 * 1.15), "roles": len(roles)}


def budget_question(est: dict, lang: str = "ar") -> tuple[str, list[str]]:
    if lang == "en":
        q = (f"Based on your idea and the kind of team it needs (about {est['roles']} core roles), I expect the team to "
             f"cost between SAR {est['low']:,} and SAR {est['high']:,}; with a margin for operations and contingency I "
             f"suggest a budget of about SAR {est['recommended']:,}. What budget do you have in mind?")
        return q, [f"Use the suggestion (SAR {est['recommended']:,})", "Under 50k", "Around 100k", "150k or more"]
    q = (f"حسب فكرتك ونوع الفريق اللي يحتاجه (حوالي {est['roles']} أدوار أساسية)، أتوقع تكلفة الفريق بين "
         f"{est['low']:,} و {est['high']:,} ريال، ومع هامش للتشغيل والطوارئ أقترح ميزانية حوالي "
         f"{est['recommended']:,} ريال. كم الميزانية اللي في بالك؟")
    return q, [f"أعتمد المقترح ({est['recommended']:,} ريال)", "أقل من 50 ألف", "حوالي 100 ألف", "150 ألف أو أكثر"]


def _accepts_estimate(t: str) -> bool:
    low = t.lower()
    return any(w in t for w in ("أعتمد", "اعتمد", "المقترح", "التقدير", "نفس اللي قلت", "موافق")) or \
        any(w in low for w in ("use the suggestion", "suggested", "recommended", "your estimate", "go with", "accept"))


def _funding_value(t: str) -> str | None:
    t, low = t.strip(), t.strip().lower()
    if t in (FUNDING_NO, FUNDING_NO_EN) or any(w in t for w in ("لا أحتاج", "لا احتاج", "ما أحتاج", "ما احتاج", "متوفر",
                                                                "ممول", "عندي تمويل")) \
            or any(w in low for w in ("no funding", "don't need", "dont need", "not needed", "self-funded",
                                      "self funded", "already have", "have the funding", "funded already")):
        return "not_needed"
    if t in (FUNDING_REQ, FUNDING_REQ_EN) or any(w in t for w in ("تمويل", "أبي دعم", "ابي دعم", "نعم", "ايه", "إيه", "أكيد")) \
            or any(w in low for w in ("request", "apply", "funding", "yes", "sure", "need support")):
        return "requested"
    return None


def _wants_revise(t: str) -> bool:
    low = t.lower()
    return t in (FIT_REVISE, FIT_REVISE_EN) or any(w in t for w in ("أعدّل", "اعدل", "أعدل")) or \
        any(w in low for w in ("revise", "change the idea", "edit the idea", "modify"))


def _wants_go(t: str) -> bool:
    low = t.lower()
    return t in (FIT_GO, FIT_GO_EN) or "نكمل" in t or "كمل" in t or \
        any(w in low for w in ("continue", "go on", "keep it", "as is", "proceed"))


def _ask(st, field: str, q: str, opts: list[str]) -> bool:
    st.pending_field, st.question, st.quick_replies = field, q, list(opts)
    st.history.append({"role": "assistant", "text": q})
    return False


def _notice(st, text: str):
    st.notices.append(text)
    st.history.append({"role": "assistant", "text": text})


def _extract(llm, st, message: str, today: date, ask_field: str | None):
    card = st.card
    try:
        out = llm.structured(CLARIFIER_SYS + _lang_rule(lang_of(st)), _j({
            "today": today, "project_idea": st.idea, "style_notes": st.style_notes, "history": st.history[-6:],
            "current_card": card.model_dump(mode="json", exclude={"needs"}), "latest_message": message,
            "ask_field": ask_field, "lang": lang_of(st)}), ClarifierOut, fast=True)
        ex = out.extracted
    except LLMError as e:
        log.warning("clarifier LLM failed, using heuristics: %s", e)
        out, ex = None, heuristic_extract(message)
    if ex.sector is None or not ex.secondary_sectors:  # keyword backstop: never ask for a sector we can see
        h = heuristic_extract(message)
        if ex.sector is None and card.sector.status == "missing":
            ex.sector = h.sector
        ex.secondary_sectors = list(ex.secondary_sectors) or [s for s in h.secondary_sectors if s != ex.sector]
    _merge(card, ex)
    for a in ex.assumed:
        if a in ASK_ORDER and getattr(card, a).status == "missing":
            _set(card, a, default_for(a, card, st.idea, today, st.budget_estimate), "assumed")
    return out


def _intake_idea(llm, st, today: date, prs: dict) -> bool:
    """The entrepreneur explained the idea: preliminary fund-fit read first, then extract whatever facts it states."""
    fit = fit_check(llm, st.idea, lang_of(st))
    _set(st.card, "fund_fit", fit.verdict, "known")
    _notice(st, fit.message.strip())
    out = _extract(llm, st, st.idea, today, next((x for x in ASK_ORDER if getattr(st.card, x).status == "missing"), None))
    if fit.verdict == "unfit":
        return _ask(st, FIT_FIELD, *intake_prompt(FIT_FIELD, lang_of(st)))
    return _next_step(llm, st, today, prs, out)


def _next_step(llm, st, today: date, prs: dict, out) -> bool:
    card, lang = st.card, lang_of(st)
    if card.deadline.value and card.start_date.value and card.deadline.value <= card.start_date.value:
        _set(card, "deadline", card.start_date.value + timedelta(90), "assumed")
    if card.sector.value and not st.budget_estimate:
        st.budget_estimate = estimate_budget(card, prs)
    est, bud = st.budget_estimate, card.budget
    if est and bud.status == "known" and bud.value and bud.value < est["low"] and not est.get("warned"):
        est["warned"] = True
        _notice(st, (f"A quick heads-up: your budget (SAR {bud.value:,}) is below the expected team cost for this kind "
                     f"of project (SAR {est['low']:,} - {est['high']:,}), so we may need to trim roles or adjust the "
                     "schedule.") if lang == "en" else
                (f"تنبيه بسيط: ميزانيتك ({bud.value:,} ريال) أقل من تكلفة الفريق المتوقعة لهالنوع من المشاريع "
                 f"({est['low']:,} - {est['high']:,} ريال)، فممكن نحتاج نقلل الأدوار أو نعدّل الجدول."))
    missing = [x for x in ASK_ORDER if getattr(card, x).status == "missing"]
    if not any(x in CORE for x in missing) or st.turns >= MAX_TURNS:
        for x in missing + (["stage"] if card.stage.status == "missing" else []):
            _set(card, x, default_for(x, card, st.idea, today, st.budget_estimate), "assumed")
        if card.show_date.value is None or (card.start_date.value and card.show_date.value < card.start_date.value):
            _set(card, "show_date", card.deadline.value, "assumed")  # launch on delivery unless told otherwise
        st.pending_field, st.question, st.quick_replies = None, None, []
        if card.team_mode.status == "missing":  # individuals vs a full-service company (not a capped question)
            return _ask_team_mode(st)
        if card.style.status == "missing":
            return _ask_style(st)
        return True
    nxt = missing[0]
    if nxt == "budget" and st.budget_estimate:
        return _ask(st, nxt, *budget_question(st.budget_estimate, lang))
    if nxt == FUNDING_FIELD:
        return _ask(st, nxt, *intake_prompt(FUNDING_FIELD, lang))
    q, opts = question_for(nxt, lang)
    # the LLM's phrasing is used only when it respects the UI language (English mode: no Arabic at all)
    ok = (lambda x: not has_ar(x)) if lang == "en" else (lambda x: True)
    if out and out.ask_field == nxt and out.question.strip() and ok(out.question):
        q = out.question.strip()
        if 2 <= len(out.quick_replies) <= 4 and all(ok(x) for x in out.quick_replies):
            opts = out.quick_replies
    return _ask(st, nxt, q, opts)


def clarify(llm, st, message: str, today: date, prs: dict | None = None) -> bool:
    """One Clarifier turn. Mutates st (card, pending_field, question, quick_replies, notices). Returns True when
    intake is done. Order: idea -> preliminary fund fit -> practical questions (the budget question carries a grounded
    estimate, then the funding choice) -> team composition (individuals / full company) -> work style. Every text it produces is in the session's UI language."""
    prs, lang = prs or {}, lang_of(st)
    st.notices = []
    st.history.append({"role": "user", "text": message})
    card, f, t = st.card, st.pending_field, message.strip()
    if f == STYLE_FIELD:
        _style_turn(llm, st, message)
        st.pending_field, st.question, st.quick_replies = None, None, []
        return True
    if f == TEAM_MODE_FIELD:
        _team_mode_turn(st, message)
        st.pending_field, st.question, st.quick_replies = None, None, []
        return _ask_style(st) if card.style.status == "missing" else True
    if f == FIT_FIELD and _wants_revise(t):
        return _ask(st, IDEA_FIELD, *intake_prompt(IDEA_FIELD, lang))
    if f == FIT_FIELD and _wants_go(t):
        return _next_step(llm, st, today, prs, None)
    if f in (FIT_FIELD, IDEA_FIELD):  # a revised idea: screen it again
        st.idea = t
        return _intake_idea(llm, st, today, prs)
    if card.fund_fit.status == "missing" and f is None:  # very first message = the idea
        return _intake_idea(llm, st, today, prs)

    st.turns += 1
    out = None
    if f == FUNDING_FIELD:
        v = _funding_value(t)
        if v:
            _set(card, "funding", v, "known")
            _notice(st, (FUNDING_ACK_EN if lang == "en" else FUNDING_ACK)[v])
        else:
            _set(card, "funding", "undecided", "assumed")
        return _next_step(llm, st, today, prs, None)
    if f == "budget" and st.budget_estimate and _accepts_estimate(t):
        _set(card, "budget", st.budget_estimate["recommended"], "known")
        return _next_step(llm, st, today, prs, None)
    quick = _quick_value(f, message, card, today) if f else None
    if f and quick is not None:
        _set(card, f, quick, "known")
    elif f and is_unsure(message):
        _set(card, f, default_for(f, card, st.idea, today, st.budget_estimate), "assumed")
        if f == "budget" and st.budget_estimate:
            _notice(st, f"No worries — I've used the suggested budget of SAR {card.budget.value:,} for now; you can "
                        "change it later." if lang == "en" else
                    f"ولا يهمك، اعتمدت الميزانية المقترحة {card.budget.value:,} ريال مبدئياً، وتقدر تعدّلها بعدين.")
    else:
        out = _extract(llm, st, message, today, f or next((x for x in ASK_ORDER if getattr(card, x).status == "missing"), None))
    return _next_step(llm, st, today, prs, out)


# ---------------------------------------------------------------- 1d. funding application draft (CDF)
class FundingDraftOut(BaseModel):
    title: str = Field(min_length=3, max_length=90)      # short project title
    summary: str = Field(min_length=10)                  # 2-3 sentences: what, where, for whom
    objectives: list[str] = Field(min_length=2, max_length=4)
    impact: str = Field(min_length=10)                   # expected cultural / community impact, 1-2 sentences


FUNDING_SYS = """You draft a funding application to the Saudi Cultural Development Fund (الصندوق الثقافي) for a
cultural project, on behalf of the entrepreneur, from their idea and project card. Write in warm, professional
Saudi Arabic (or English when `lang` is "en"). `title`: a short, specific project title (3-8 words). `summary`:
2-3 sentences on what will be produced, where, and for whom. `objectives`: 2-4 concrete objectives (one short
sentence each). `impact`: 1-2 sentences on the expected cultural and community impact. Use only facts from the
input; never invent numbers, partners, awards or audiences.""" + NO_EMOJI

FUNDING_DOCS = [
    ("entity", "وثيقة سارية تثبت الكيان: سجل تجاري أو وثيقة عمل حر أو ترخيص مهني",
     "A valid entity document: commercial registration, freelance document or professional licence"),
    ("plan", "وصف المشروع وأهدافه (معبّأ في النموذج أعلاه)", "Project description and objectives (filled in above)"),
    ("budget", "تفصيل الميزانية مع عروض أسعار للأدوار الرئيسية", "A budget breakdown with quotes for the key roles"),
    ("timeline", "جدول زمني للمشروع بمراحله ومواعيده", "A project timeline with its phases and dates"),
    ("portfolio", "ملف أعمال سابقة لك أو لفريق العمل", "A portfolio of previous work by you or the team"),
]
FUNDING_TERMS = [  # shown under "terms and conditions"; accepted with one checkbox
    ("صحة البيانات وأنها تخص مشروعاً ثقافياً يُنفذ داخل المملكة.",
     "The information is accurate and relates to a cultural project delivered in Saudi Arabia."),
    ("استخدام مبلغ التمويل للمشروع وبنوده المذكورة في الطلب فقط.",
     "Funding is used only for this project and the items stated in the application."),
    ("استخراج التصاريح المطلوبة قبل مواعيدها وتقديم ما يثبت ذلك عند الطلب.",
     "Required permits are obtained before their deadlines, with proof on request."),
    ("قرار التمويل للصندوق الثقافي وحده، وهذا النموذج لا يعني الموافقة.",
     "The funding decision rests solely with the Cultural Development Fund; this form is not an approval."),
]


def funding_draft_text(llm, st) -> FundingDraftOut:
    c, lang = st.card, lang_of(st)
    try:
        out = llm.structured(FUNDING_SYS + _lang_rule(lang), _j({
            "project_idea": st.idea, "style": c.style.value, "sector": c.sector.value,
            "secondary_sectors": c.secondary_sectors, "city": c.city.value, "budget": c.budget.value,
            "start_date": c.start_date.value, "deadline": c.deadline.value, "lang": lang}), FundingDraftOut, fast=True)
        if lang != "en" or not has_ar(out.title + out.summary + out.impact + " ".join(out.objectives)):
            return out
        raise LLMError("wrong-language funding draft")
    except Exception as e:  # provider/stub failure -> grounded template from the card
        log.warning("funding draft LLM failed, using template: %s", e)
    sec = c.sector.value or "film"
    city = (tr(c.city.value, "en") if lang == "en" else c.city.value) if c.city.value else ""
    idea = re.sub(r"\s*(،|,)?\s*(و?ب?الميزاني[ةه]|ب?ميزاني[ةه]|و?الميزانيه|budget|with a budget|من\s+\d{4}-|from\s+\d{4}-|\d{4}-\d{2}-\d{2}).*$",
                  "", st.idea.strip(), flags=re.I).strip(" ،,.") or st.idea.strip()
    if lang == "en":
        name = SECTORS_EN.get(sec, "cultural")
        return FundingDraftOut(
            title=(idea[:60] if not has_ar(idea) else f"{name.capitalize()} project{' in ' + city if city else ''}"),
            summary=f"A {name} project{' in ' + city if city else ''}: {idea if not has_ar(idea) else 'details in the project card'}. "
                    "It will be delivered by a specialised local team assembled through Wasl.",
            objectives=["Produce a high-quality cultural work that reflects Saudi identity",
                        "Engage local talent and practitioners in delivering the project",
                        "Reach a wide audience through a public launch"],
            impact="The project supports the cultural sector by creating work for local practitioners and presenting Saudi culture to the public.")
    name = SECTORS.get(sec, "ثقافي")
    return FundingDraftOut(
        title=idea[:60],
        summary=f"مشروع في مجال {name}{' في ' + city if city else ''}: {idea}. ينفذه فريق محلي متخصص تم تشكيله عبر وصل.",
        objectives=["تقديم عمل ثقافي بجودة عالية يعكس الهوية السعودية", "إشراك المواهب والممارسين المحليين في تنفيذ المشروع",
                    "الوصول لجمهور واسع عبر إطلاق المشروع للعامة"],
        impact="يدعم المشروع القطاع الثقافي بخلق فرص عمل للممارسين المحليين وتقديم الثقافة السعودية للجمهور.")


# ---------------------------------------------------------------- 2. Requirements
class NeedDraft(BaseModel):
    role: str
    reason: str
    consequence_if_ignored: str = ""
    reason_en: str = ""            # the same reason in plain English
    consequence_en: str = ""       # the same consequence in plain English
    importance: float = Field(0.7, ge=0, le=1)
    confidence: float = Field(0.7, ge=0, le=1)
    phase: str
    start: date | None = None
    end: date | None = None
    remote_ok: bool = False
    mentioned: bool = True
    sector: str | None = None  # set only for a role taken from a secondary_playbooks entry
    role_en: str = ""          # English name of the role (display only; `role` stays the exact playbook role)


class RequirementsOut(BaseModel):
    needs: list[NeedDraft]


REQUIREMENTS_SYS = """You are the Requirements agent for Wasl. Given a project card, the user's idea and a sector
playbook, list the 3-6 practitioner roles this project needs. `role` MUST be copied EXACTLY from the playbook's
typical_roles[].role (never invent or rename a role, e.g. no translator if it isn't listed; we only staff listed
roles). Include roles the user mentioned (mentioned=true) AND important listed roles they forgot (mentioned=false,
with a concrete consequence_if_ignored, using commonly_forgotten_needs when relevant). Extra advice that is not a
listed role (translation, permits, insurance...) belongs in `reason`/`consequence_if_ignored` text only.
Write reason and consequence_if_ignored in plain Arabic, and ALSO give the same two texts in plain English in
reason_en and consequence_en (English only, no Arabic). `phase` must be one of the playbook phases. start/end must lie inside
[start_date, deadline] and follow the phase order. remote_ok=true only for work that can be done remotely
(editing, design, research), never for on-site work. importance/confidence in [0,1].
Hybrid projects: if `secondary_playbooks` is non-empty, the project also draws on those sectors (e.g. a fashion
show rooted in heritage). You MAY add at most 2 roles copied EXACTLY from a secondary playbook's typical_roles
when the main playbook doesn't already cover that expertise; set `sector` to that playbook's sector for them and
use a main-playbook phase. Leave `sector` null for main-playbook roles. Give `role_en`, the English name of
each role.""" + NO_EMOJI


def _canon_role(role: str, typical: list[str]) -> str | None:
    """Map a drafted role onto a playbook typical role (exact, or its first two words appear in the draft)."""
    r = role.strip()
    if r in typical:
        return r
    words = set(r.split())
    for t in typical:
        if set(t.split()[:2]) <= words:
            return t
    return None


def load_playbook(sector: str) -> dict:
    p = config.PLAYBOOK_DIR / f"{sector}.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {"phases": [], "typical_roles": []}


def _phase_windows(phases: list[str], start: date, end: date) -> dict[str, tuple[date, date]]:
    n = max(len(phases), 1)
    span = max((end - start).days, n)
    out = {}
    for i, ph in enumerate(phases):
        a = start + timedelta(span * i // n)
        b = start + timedelta(span * (i + 1) // n - (0 if i == n - 1 else 1))
        out[ph] = (a, max(a, b))
    return out


def _fallback_needs(card: ProjectCard, idea: str, pb: dict) -> list[NeedDraft]:
    forgotten = {x["role"]: x["why"] for x in pb.get("commonly_forgotten_needs", [])}
    out = []
    for r in pb.get("typical_roles", []):
        if r["importance"] < 0.6:
            continue
        said = any(w in idea for w in r["role"].split() if len(w) > 2)
        out.append(NeedDraft(role=r["role"], phase=r["phase"], importance=r["importance"], confidence=0.6,
                             reason=f"دور أساسي في مشاريع {SECTORS.get(card.sector.value, '')}",
                             reason_en=f"A core role in {SECTORS_EN.get(card.sector.value, 'cultural')} projects",
                             consequence_if_ignored=forgotten.get(r["role"], ""),
                             consequence_en=tr(forgotten.get(r["role"], ""), "en"), mentioned=said,
                             remote_ok=r["phase"] in ("post_production", "design", "research")))
    return out


def requirements(llm, st) -> list[Need]:
    card, sector = st.card, st.card.sector.value
    pb = load_playbook(sector)
    sec_pbs = {s: load_playbook(s) for s in card.secondary_sectors if s != sector}
    start, end = card.start_date.value, card.deadline.value
    try:
        drafts = llm.structured(REQUIREMENTS_SYS, _j({
            "project_idea": st.idea, "style_notes": st.style_notes,
            "card": card.model_dump(mode="json", exclude={"needs"}), "playbook": pb,
            "secondary_playbooks": [{"sector": s, "typical_roles": p.get("typical_roles", [])}
                                    for s, p in sec_pbs.items()]}), RequirementsOut).needs
        if not drafts:
            raise LLMError("no needs")
    except LLMError as e:
        log.warning("requirements LLM failed, using playbook: %s", e)
        drafts = _fallback_needs(card, st.idea, pb)
    typical = [r["role"] for r in pb.get("typical_roles", [])]
    order = pb.get("phases") or []
    st.tips = []
    if typical:
        kept, seen, extra = [], set(), 0
        for d in drafts:
            ds = d.sector if d.sector in sec_pbs else None
            c = _canon_role(d.role, [r["role"] for r in sec_pbs[ds].get("typical_roles", [])] if ds else typical)
            if c is None and ds:  # mislabelled sector: try the main playbook
                ds, c = None, _canon_role(d.role, typical)
            if c is None:
                st.events.append(f"اقتراح إضافي (خارج أدوار الدليل): {d.role}")
                st.tips.append({"ar": d.role, "en": d.role_en or tr(d.role, "en")})
            elif c not in seen and not (ds and extra >= 2):
                seen.add(c)
                extra += bool(ds)
                upd = {"role": c, "sector": ds}
                if d.phase not in order and not ds:  # tree / timeline labels are keyed by the playbook phases
                    pb_phase = next((r["phase"] for r in pb.get("typical_roles", []) if r["role"] == c), None)
                    upd["phase"] = pb_phase or (order[0] if order else d.phase)
                if ds and d.phase not in order:
                    upd["phase"] = order[0] if order else d.phase
                kept.append(d.model_copy(update=upd))
        drafts = kept or _fallback_needs(card, st.idea, pb)
    drafts = drafts[:6]
    used = sorted({d.phase for d in drafts}, key=lambda p: order.index(p) if p in order else 99)
    wins = _phase_windows(used, start, end)
    forgotten = {x["role"]: x["why"] for x in pb.get("commonly_forgotten_needs", [])}
    needs = []
    for i, d in enumerate(drafts):
        a, b = max(d.start or start, start), min(d.end or end, end)
        if not (d.start and d.end) or a > b:
            a, b = wins[d.phase]
        cons = d.consequence_if_ignored or forgotten.get(d.role, "")
        if not d.mentioned and not cons:
            cons = "قد يتأثر المشروع جودةً أو جدولاً"
        cons_en = d.consequence_en if d.consequence_en and not has_ar(d.consequence_en) else tr(cons, "en")
        reason_en = d.reason_en if d.reason_en and not has_ar(d.reason_en) else tr(d.reason, "en")
        needs.append(Need(id=f"n{i + 1}", role=d.role, sector=d.sector or sector, reason=d.reason,
                          consequence_if_ignored=cons, reason_en="" if has_ar(reason_en) else reason_en,
                          consequence_en="" if has_ar(cons_en) else cons_en,
                          importance=d.importance, confidence=d.confidence, phase=d.phase, phase_window=(a, b),
                          remote_ok=d.remote_ok, mentioned=d.mentioned))
    return apply_team_mode(needs, card, pb)


def need_text(n: Need, lang: str) -> dict:
    """Display texts of one need in the UI language (Arabic stays canonical)."""
    if lang != "en":
        return {"role": n.role, "reason": n.reason, "consequence_if_ignored": n.consequence_if_ignored}
    if n.custom:  # typed by the project owner: shown exactly as written
        return {"role": n.role, "reason": n.reason_en or CUSTOM_REASON_EN, "consequence_if_ignored": n.consequence_en}
    reason = n.reason_en or tr(n.reason, "en")
    cons = n.consequence_en or tr(n.consequence_if_ignored, "en")
    role = tr(n.role, "en")
    if has_ar(reason):
        reason = f"Needed for the {PHASES_EN.get(n.phase, n.phase)} phase of the project"
    if has_ar(cons):
        cons = EN["قد يتأثر المشروع جودةً أو جدولاً"]
    return {"role": role if not has_ar(role) else f"{PHASES_EN.get(n.phase, 'Project').capitalize()} specialist",
            "reason": reason, "consequence_if_ignored": cons}


# ---------------------------------------------------------------- 3. Coordinator
class ConcessionOption(BaseModel):
    id: str
    kind: Literal["extra_budget_sar", "shift_days", "allow_remote_needs"]
    value: int | list[str]
    label: str
    detail: str = ""


def _role(needs: dict[str, Need], nid: str, lang: str = "ar") -> str:
    return need_text(needs[nid], lang)["role"] if nid in needs else nid


def explain_blocking(res: SolveResult, needs: dict[str, Need], city: str | None, lang: str = "ar") -> list[str]:
    if lang == "en":
        return _explain_blocking_en(res, needs, city)
    out = []
    for b in res.blocking_constraints:
        nid = b.split(":")[0]
        if "pinned practitioner" in b:
            out.append(f"العضو المقترح لدور «{_role(needs, nid)}» ما يمكن تثبيته (مثبّت على أكثر من دور أو غير متاح كمرشح).")
        elif "no candidates retrieved" in b:
            out.append(f"ما لقينا أي مرشح مناسب لدور «{_role(needs, nid)}».")
        elif "no candidate available" in b:
            out.append(f"ما فيه مرشح متاح لدور «{_role(needs, nid)}» في الفترة المطلوبة.")
        elif "located in" in b:
            out.append(f"المرشحين المتاحين لدور «{_role(needs, nid)}» خارج {city or 'المدينة'} والعمل عن بُعد غير مسموح.")
        elif b.startswith("budget"):
            m = re.search(r"(\d+) > (\d+)", b)
            out.append(f"أرخص فريق ممكن يكلف {int(m.group(1)):,} ريال والميزانية {int(m.group(2)):,} ريال." if m
                       else "الميزانية ما تكفي لأي فريق مكتمل.")
        elif "double-booking" in b:
            out.append("نفس الشخص هو الخيار الوحيد لأكثر من دور، والشخص الواحد ما يأخذ إلا دور واحد.")
        else:
            out.append(b)
    return out


def _explain_blocking_en(res: SolveResult, needs: dict[str, Need], city: str | None) -> list[str]:
    out = []
    for b in res.blocking_constraints:
        nid, r = b.split(":")[0], _role(needs, b.split(":")[0], "en")
        if "pinned practitioner" in b:
            out.append(f"The member you suggested for “{r}” can't be locked in (pinned to more than one role or not "
                       f"an eligible candidate).")
        elif "no candidates retrieved" in b:
            out.append(f"We found no suitable candidate for “{r}”.")
        elif "no candidate available" in b:
            out.append(f"No candidate for “{r}” is available during the required period.")
        elif "located in" in b:
            out.append(f"The available candidates for “{r}” are outside {tr(city, 'en') or 'the city'} and remote "
                       f"work isn't allowed.")
        elif b.startswith("budget"):
            m = re.search(r"(\d+) > (\d+)", b)
            out.append(f"The cheapest possible team costs SAR {int(m.group(1)):,} but the budget is SAR "
                       f"{int(m.group(2)):,}." if m else "The budget doesn't cover any complete team.")
        elif "double-booking" in b:
            out.append("The same person is the only option for more than one role, and one person can take only one role.")
        else:
            out.append(b)
    return out


def concession_options(res: SolveResult, needs: dict[str, Need], lang: str = "ar") -> list[ConcessionOption]:
    out = []
    for i, c in enumerate(res.min_concessions):
        if lang == "en":
            label = (f"Increase the budget by SAR {c.value:,}" if c.kind == "extra_budget_sar"
                     else f"Shift the schedule by {c.value} days" if c.kind == "shift_days"
                     else "Allow remote work for: " + ", ".join(_role(needs, n, "en") for n in c.value))
        elif c.kind == "extra_budget_sar":
            label = f"زيادة الميزانية {c.value:,} ريال"
        elif c.kind == "shift_days":
            label = f"تأجيل الجدول {c.value} يوم"
        else:
            label = "السماح بالعمل عن بُعد لدور: " + "، ".join(_role(needs, n) for n in c.value)
        out.append(ConcessionOption(id=f"c{i + 1}", kind=c.kind, value=c.value, label=label, detail=c.detail))
    return out


# ---------------------------------------------------------------- 4. Explainer
class ExplainOut(BaseModel):
    explanations: dict[str, str]  # need_id -> justification (Arabic, or English in "en" mode)
    brief_intro: str = ""


EXPLAINER_SYS = """You are the Explainer for Wasl. For each member write 1-2 concise sentences in plain Arabic
explaining why they fit their role. Use ONLY the facts given: their past_works (quote work titles exactly inside
«»), is_rising_talent, collaborators_in_team and score_breakdown. Never mention any person or work not present in
the facts. Key `explanations` by need_id. If a member has `out_of_scope` (not null), end their explanation with one
short, friendly sentence saying their fee includes a small extra (the given surcharge) because the work is outside
their usual scope, e.g. "وأُضيفت إضافة بسيطة على الأتعاب لكونه خارج نطاق عمله المعتاد". `entity_type` tells who fills
the role: "specialized_agency" -> present it as a specialized agency (شركة متخصصة) that supplies that service to the
team; "full_company" -> a full-service company (شركة تنفيذ كاملة) whose own crew covers every role in `services`;
`custom_role` true -> a role the owner added themselves for a person they know. `project.team_composition` explains
the team setup: mention it in `brief_intro`. If `need_brief_intro` is
true, also write `brief_intro`: 2-3 sentences in Arabic summarising the project for a message to the team (no names).""" + NO_EMOJI

EXPLAINER_SYS_EN = """You are the Explainer for Wasl. For each member write 1-2 concise sentences in plain ENGLISH
explaining why they fit their role. Use ONLY the facts given: their past_works (quote work titles exactly as given,
inside «»), is_rising_talent, collaborators_in_team and score_breakdown. Write names exactly as given. Never mention
any person or work not present in the facts. Key `explanations` by need_id. If a member has `out_of_scope` (not
null), end their explanation with one short, friendly sentence saying their fee includes a small extra (the given
surcharge) because the work is outside their usual scope, e.g. "A small extra was added to the fee because this is
outside their usual work scope." `entity_type` tells who fills the role: "specialized_agency" -> present it as a
specialized agency that supplies that service to the team; "full_company" -> a full-service company whose own crew
covers every role in `services`; `custom_role` true -> a role the owner added themselves for a person they know.
`project.team_composition` explains the team setup: mention it in `brief_intro`. If `need_brief_intro` is true, also
write `brief_intro`: 2-3 sentences in English summarising the project for a message to the team (no names). English
only — no Arabic words or script.""" + NO_EMOJI

OOS_MARK = "خارج نطاق عمله المعتاد"
OOS_MARK_EN = "outside their usual work scope"


def member_facts(nid: str, need: Need, p: Practitioner, c: Candidate | None, team_ids: set[str],
                 prs: dict[str, Practitioner], oos=None, lang: str = "ar") -> dict:
    L = (lambda x: tr(x, "en")) if lang == "en" else (lambda x: x)
    return {"need_id": nid, "role": need_text(need, lang)["role"], "name": L(p.name), "city": L(p.city),
            "past_works": [{"title": L(w.title), "year": w.year, "role": L(w.role), "description": L(w.description)}
                           for w in p.past_works],
            "is_rising_talent": p.is_rising_talent,
            "collaborators_in_team": [L(prs[x].name) for x in sorted(p.collaborators & team_ids) if x in prs],
            "score_breakdown": c.score_breakdown.model_dump() if c else None,
            "lang": lang, "entity_type": p.entity_type if p.entity_type != "individual" else None,
            "entity_label": entity_label(p.entity_type, lang), "custom_role": need.custom,
            "services": [L(x) for x in p.services],
            "out_of_scope": {"surcharge_sar": oos.surcharge, "reason": oos.reason,
                             "note": oos.note_en if lang == "en" else oos.note_ar} if oos else None}


def _with_oos_note(text: str, f: dict) -> str:
    o = f.get("out_of_scope")
    if not o or OOS_MARK in text or OOS_MARK_EN in text:
        return text
    return f"{text.rstrip()} {o['note']}"


def template_explanation_en(f: dict) -> str:
    w = f["past_works"][0] if f["past_works"] else None
    s = f"{f['name']} ({f['city']}) is a good fit for the {f['role']} role"
    if f.get("entity_type") == "specialized_agency":
        s = f"{f['name']} ({f['city']}) is a specialized agency that covers the {f['role']} service for the team"
    elif f.get("entity_type") == "full_company":
        s = f"{f['name']} ({f['city']}) is a full-service company that delivers the whole project"
        if f.get("services"):
            s += f" with its own crew ({', '.join(f['services'])})"
    elif f.get("custom_role"):
        s = f"{f['name']} takes the custom role “{f['role']}” that you added"
    if w:
        s += f"; their work includes «{w['title']}» ({w['year']}) as {w['role']}"
    if f["is_rising_talent"]:
        s += ", and they are a rising talent"
    if f["collaborators_in_team"]:
        s += f", and they have worked with {' and '.join(f['collaborators_in_team'])} before"
    sb = f["score_breakdown"]
    if sb:
        s += f". Specialty match {sb['specialty']:.0%}, availability {sb['availability']:.0%}"
    return _with_oos_note(s + ".", f)


def template_explanation(f: dict) -> str:
    if f.get("lang") == "en":
        return template_explanation_en(f)
    w = f["past_works"][0] if f["past_works"] else None
    s = f"{f['name']} ({f['city']}) مناسب لدور {f['role']}"
    if f.get("entity_type") == "specialized_agency":
        s = f"{f['name']} ({f['city']}) شركة متخصصة تغطي خدمة {f['role']} للفريق"
    elif f.get("entity_type") == "full_company":
        s = f"{f['name']} ({f['city']}) شركة تنفيذ كاملة تنفذ المشروع كله"
        if f.get("services"):
            s += f" بطاقمها ({'، '.join(f['services'])})"
    elif f.get("custom_role"):
        s = f"{f['name']} يتولى الدور المخصص “{f['role']}” اللي أضفته"
    if w:
        s += f"، ومن أعماله «{w['title']}» ({w['year']}) بدور {w['role']}"
    if f["is_rising_talent"]:
        s += "، وهو من المواهب الصاعدة"
    if f["collaborators_in_team"]:
        s += f"، وسبق له العمل مع {' و'.join(f['collaborators_in_team'])}"
    sb = f["score_breakdown"]
    if sb:
        s += f". التوافق مع التخصص {sb['specialty']:.0%} والتوفر {sb['availability']:.0%}"
    return _with_oos_note(s + ".", f)


def explain(llm, members: list[dict], project: dict, need_intro: bool, lang: str = "ar") -> ExplainOut:
    try:
        out = llm.structured(EXPLAINER_SYS_EN if lang == "en" else EXPLAINER_SYS,
                             _j({"project": project, "members": members, "need_brief_intro": need_intro,
                                 "lang": lang}), ExplainOut)
    except LLMError as e:
        log.warning("explainer LLM failed, using templates: %s", e)
        out = ExplainOut(explanations={})
    if lang == "en":  # English mode is 100% English: any Arabic slip falls back to the grounded template
        out.explanations = {k: v for k, v in out.explanations.items() if not has_ar(v)}
        if has_ar(out.brief_intro):
            out.brief_intro = ""
    for f in members:
        if not out.explanations.get(f["need_id"], "").strip():
            out.explanations[f["need_id"]] = template_explanation(f)
        else:
            out.explanations[f["need_id"]] = _with_oos_note(out.explanations[f["need_id"]], f)
    return out


# ---------------------------------------------------------------- 5. Advisor (post-build consultation)
class AdvisorOut(BaseModel):
    answer: str
    quick_replies: list[str] = []


ADVISOR_SYS = """You are the Wasl (وصل) project Advisor: a seasoned Saudi cultural-production consultant who stays with
the user after their team is built. You receive the full project context — card, selected team (roles, members,
fees, any out-of-scope surcharge, backups, why each was chosen), budget breakdown, phased timeline, the sector
playbook (phases, permits, commonly forgotten needs) and, if no team fits yet, the blocking reasons and
concessions — plus the recent consultation history and the user's new message.
Answer in warm, natural, concise Saudi Arabic (switch to English only if the user writes in English), 2-6 short
sentences or a few compact bullet lines. Be concrete and grounded: use ONLY members, numbers, dates and permits
present in the context; never invent people, works or prices. You can explain the workflow and hand-offs between
members, suggest how to sequence phases, flag risks, advise on contracts/permits, and propose adjustments — for
changes to budget, schedule, remote work, swapping or pinning a member, tell the user exactly which control to use
(شريط «ماذا لو؟» للميزانية/الجدول/العمل عن بُعد، زر «محاكاة رفض العضو» للتبديل بالبديل، «اقترح عضواً» للتثبيت).
`team_mode` and `team_composition` say how the team is built (independent individuals, a specialized agency such
as a casting or modeling agency inside the team, or one full-service company); each team member carries `entity`
(its kind) — explain that composition plainly when asked who is on the team or why a company is included.
Give 0-3 short follow-up quick_replies the user might tap next (Arabic).
If `lang` is "en": answer and quick_replies in clear English ONLY (no Arabic words or script), refer to the controls
as the "What if?" bar, the "Simulate decline" button and "Suggest a member", and use member names exactly as given.""" + NO_EMOJI


def _fallback_advice_en(ctx: dict, question: str) -> AdvisorOut:
    q, lines = question.lower(), []
    team, b = ctx.get("team") or [], ctx.get("budget_breakdown") or {}
    if any(w in q for w in ("budget", "cost", "fee", "price", "ميزان", "تكلف")) and b:
        lines.append(f"The team costs SAR {b.get('team_cost', 0):,} out of a SAR {b.get('budget', 0):,} budget "
                     f"(SAR {b.get('remaining', 0):,} remaining).")
        lines += [f"- {m['role']}: {m['member']} ~SAR {m['cost']:,}" + (" (includes a small out-of-scope extra)"
                                                                       if m.get("out_of_scope") else "") for m in team]
    elif any(w in q for w in ("team", "agency", "company", "who", "casting", "model")) and ctx.get("team_composition"):
        lines.append(f"Team setup ({ctx.get('team_mode_label') or 'not set'}): {ctx['team_composition']}")
        lines += [f"- {m['role']}: {m['member']}" + (f" [{m['entity']}]" if m.get("entity") else "") for m in team]
    elif any(w in q for w in ("permit", "licen", "approval", "تصريح", "تصاريح")):
        ps = ctx.get("playbook", {}).get("permits", [])
        lines.append("Permits usually required: " + (", ".join(ps) if ps else "no permits are recorded for this sector."))
    elif ctx.get("timeline"):
        lines.append("Suggested workflow:")
        lines += [f"- {t['phase_en']} ({t['start']} → {t['end']}): " + ", ".join(
            f"{r} ({m})" for r, m in zip(t["roles"], t["members"])) for t in ctx["timeline"]]
    else:
        lines += ctx.get("blocking") or ["No complete team yet."]
    lines.append("You can adjust the budget or schedule from the “What if?” bar, or swap any member for their backup.")
    return AdvisorOut(answer="\n".join(lines), quick_replies=["How should I split the budget?",
                                                               "What's the workflow between members?",
                                                               "Which permits do I need?"])


def _fallback_advice(ctx: dict, question: str) -> AdvisorOut:
    if ctx.get("lang") == "en":
        return _fallback_advice_en(ctx, question)
    q = question
    lines = []
    team = ctx.get("team") or []
    b = ctx.get("budget_breakdown") or {}
    if any(w in q for w in ("ميزان", "تكلف", "سعر", "أتعاب", "budget", "cost")) and b:
        lines.append(f"تكلفة الفريق {b.get('team_cost', 0):,} ريال من ميزانية {b.get('budget', 0):,} ريال "
                     f"(المتبقي {b.get('remaining', 0):,} ريال).")
        lines += [f"- {m['role']}: {m['member']} ~{m['cost']:,} ريال" + (" (تشمل إضافة بسيطة لكونه خارج نطاق عمله المعتاد)"
                                                                          if m.get("out_of_scope") else "") for m in team]
    elif any(w in q for w in ("الفريق", "فريق", "شركة", "وكالة", "ممثلين", "مودلز", "مين")) and ctx.get("team_composition"):
        lines.append(f"تكوين الفريق ({ctx.get('team_mode_label') or 'غير محدد'}): {ctx['team_composition']}")
        lines += [f"- {m['role']}: {m['member']}" + (f" [{m['entity']}]" if m.get("entity") else "") for m in team]
    elif any(w in q for w in ("تصريح", "تصاريح", "رخص", "permit")):
        ps = ctx.get("playbook", {}).get("permits", [])
        lines.append("التصاريح المطلوبة عادةً: " + ("، ".join(ps) if ps else "لا توجد تصاريح مسجلة لهذا القطاع."))
    elif ctx.get("timeline"):
        lines.append("تسلسل العمل المقترح:")
        lines += [f"- {t['phase_ar']} ({t['start']} ← {t['end']}): " + "، ".join(
            f"{r} ({m})" for r, m in zip(t["roles"], t["members"])) for t in ctx["timeline"]]
    else:
        lines += ctx.get("blocking") or ["ما فيه فريق مكتمل بعد."]
    lines.append("تقدر تعدّل الميزانية أو الجدول من شريط «ماذا لو؟»، أو تبدّل أي عضو بالبديل.")
    return AdvisorOut(answer="\n".join(lines), quick_replies=["كيف أوزع الميزانية؟", "وش تسلسل العمل بين الفريق؟", "وش التصاريح المطلوبة؟"])


def consult(llm, ctx: dict, history: list[dict], message: str) -> AdvisorOut:
    lang = ctx.get("lang", "ar")
    try:
        out = llm.structured(ADVISOR_SYS + _lang_rule(lang), _j({"project": ctx, "history": history[-8:],
                                                                 "message": message, "lang": lang}),
                             AdvisorOut, fast=True)
        if not out.answer.strip():
            raise LLMError("empty advice")
        if lang == "en" and has_ar(out.answer):
            raise LLMError("advice not in English")
        out.quick_replies = [q for q in out.quick_replies if q.strip() and not (lang == "en" and has_ar(q))][:3]
        return out
    except LLMError as e:
        log.warning("advisor LLM failed, using grounded summary: %s", e)
        return _fallback_advice(ctx, message)


# ---------------------------------------------------------------- Final Check (deterministic)
QUOTED = re.compile(r"«([^»]+)»")


def check_team(res: SolveResult, needs: list[Need], budget: int | None, city: str | None,
               cands: dict[str, list[Candidate]], prs: dict[str, Practitioner],
               pinned: set[str] = frozenset()) -> list[str]:
    """pinned: need ids whose primary was chosen by the user (availability/location not enforced for them)."""
    issues = []
    t = res.team
    if not res.feasible or t is None:
        return ["no feasible team"]
    cost = {(c.need_id, c.practitioner_id): c.estimated_cost for cs in cands.values() for c in cs}
    for n in needs:
        pid = t.assignments.get(n.id)
        if pid is None:
            issues.append(f"{n.id}: unassigned")
            continue
        for kind, x in (("assigned", pid), ("backup", t.backups.get(n.id))):
            if x is None:
                continue
            if x not in prs:
                issues.append(f"{n.id}: {kind} {x} not in DB")
                continue
            if kind == "assigned" and n.id in pinned:
                continue
            if not _avail(prs[x], n.phase_window):
                issues.append(f"{n.id}: {kind} {x} unavailable")
            in_scope = _loc(prs[x], n, city)
            flagged = kind == "assigned" and n.id in t.out_of_scope
            if not in_scope and not flagged:
                issues.append(f"{n.id}: {kind} {x} location mismatch")
            elif flagged and (in_scope or t.out_of_scope[n.id].surcharge <= 0):
                issues.append(f"{n.id}: out-of-scope flag inconsistent")
        if n.entity_type and pid in prs and n.id not in pinned and prs[pid].entity_type != n.entity_type:
            issues.append(f"{n.id}: assigned {pid} is not a {n.entity_type}")
        if t.backups.get(n.id) == pid:
            issues.append(f"{n.id}: backup equals primary")
    if len(set(t.assignments.values())) < len(t.assignments):
        issues.append("same practitioner assigned to more than one role")
    total = sum(t.cost_of(n, cost.get((n, p), 0)) for n, p in t.assignments.items())
    if total != t.total_cost:
        issues.append(f"total_cost {t.total_cost} != sum {total}")
    if budget is not None and t.total_cost > budget:
        issues.append(f"total_cost {t.total_cost} > budget {budget}")
    return issues


def check_texts(texts: dict[str, str], team: dict[str, str], prs: dict[str, Practitioner],
                backups: dict[str, str] | None = None) -> list[str]:
    """Names: only team members (and their real DB collaborators) may appear. «Titles»: must be real names/works."""
    issues = []
    team_ids = set(team.values()) | set((backups or {}).values())
    for nid, txt in texts.items():
        pid = team.get(nid)
        allowed = team_ids | (prs[pid].collaborators if pid in prs else set())
        for p in prs.values():
            if p.id not in allowed and (p.name in txt or (tr(p.name, "en") != p.name and tr(p.name, "en") in txt)):
                issues.append(f"{nid}: mentions non-team practitioner {p.name}")
        known = {w.title for x in allowed if x in prs for w in prs[x].past_works} | {prs[x].name for x in allowed if x in prs}
        known |= {tr(k, "en") for k in known}
        for q in QUOTED.findall(txt):
            if q.strip() not in known:
                issues.append(f"{nid}: unknown quoted title «{q}»")
    return issues
