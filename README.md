<div align="center">

# Wasl · وصل

**From a cultural idea to a ready-to-fund team.**<br>
An AI advisor that understands a cultural project, maps what it needs, and assembles the best-fit team within its budget and dates.

[![Live Demo](https://img.shields.io/badge/Live_Demo-wasl--alpha--weld.vercel.app-0d121c?logo=vercel&logoColor=white)](https://wasl-alpha-weld.vercel.app)
[![AgentX Riyadh Finalist](https://img.shields.io/badge/AgentX_Riyadh-Finalist-8c5a2b)](#hackathon-context)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Gemini 2.5 Flash](https://img.shields.io/badge/Gemini-2.5_Flash-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Google OR-Tools](https://img.shields.io/badge/Google_OR--Tools-CP--SAT-EA4335?logo=google&logoColor=white)](https://developers.google.com/optimization)

### Live Demo: **https://wasl-alpha-weld.vercel.app**

Full Arabic (RTL) and English (LTR) support, switchable at any point in the conversation.

[Screenshots](#ui-showcase) · [Features](#key-features) · [Architecture](#architecture) · [Quick start](#quick-start) · [Team](#team)

</div>

---

## Hackathon context

**Wasl (وصل)** was built as a solution for the **Cultural Development Fund (الصندوق الثقافي, CDF)** challenge in the **Culture & Heritage track at the AgentX Riyadh Hackathon**.

The team **qualified for the finals**:

| | Participated | Reached the finals |
|---|---:|---:|
| **Teams** | 220 | **36** |
| **Participants** | 1,037 | **150** |

**The problem.** People with a strong cultural idea often don't know which specialists it needs, what they cost, which permits have lead times, or whether the project suits the fund.

**What Wasl does.** The project owner describes the idea in everyday Arabic or English. Wasl asks only for what is missing, maps the roles the project needs, picks a team that satisfies budget and availability, explains each choice, and prepares a funding application.

## UI showcase

### 1. Bilingual chat, project card and critical deadlines

The same flow in English (LTR) and Arabic (RTL). Each fact on the card is marked known, assumed or missing.

![Wasl landing page in English and Arabic, with the chat, project card and critical deadlines](docs/screenshots/chat-project-card.png)

### 2. Interactive 2D needs tree

Roles grouped by project phase. Clicking a phase or role zooms in; "Full tree" zooms back out. Dashed cards are needs Wasl inferred that the owner did not mention.

![Needs tree: full view on the left, zoomed in on the Design phase on the right](docs/screenshots/needs-tree-2d.png)

### 3. Team, What-If simulator and practitioner profiles

Every member comes with cost, fit, location, availability and a short justification. Names open contact details and a photo portfolio.

![Team cards with the What-If bar, a practitioner portfolio and the contact modal](docs/screenshots/team-and-portfolio.png)

### 4. Final report and funding request

A CDF-branded executive report that prints to PDF, and a funding application pre-filled from the conversation.

![Final project report and the pre-filled funding application](docs/screenshots/final-report.png)

## Key features

**Understanding the project**
- **Hybrid multi-sector understanding.** Film, fashion and heritage projects, including ideas that span more than one, such as a heritage-inspired fashion show.
- **Fund-fit check and budget estimate** during intake, before any team is built.
- **2D zoomable needs tree** with pan, zoom and keyboard control. Any suggested need can be dropped.

**Building the team**
- **OR-Tools CP-SAT solver.** Budget and availability are hard constraints. Working outside a member's usual location is a soft one: it is used only when no in-scope team exists, and adds a 5% surcharge (minimum SAR 500).
- **Three team setups:** independent individuals plus specialized agencies where the sector needs them, one full-service company, or let Wasl suggest.
- **Pinned members and custom roles.** Lock in a practitioner, or bring someone external, including roles outside the list through **"غير ذلك" / "Other"**.
- **What-If simulator.** Change the budget, shift the schedule, allow remote work or simulate a member declining, and the team is solved again. If no team fits, Wasl proposes the smallest concessions that would make one possible.

**Delivering it**
- **Critical deadlines** for permits, team availability and the show day, recalculated when the start, delivery or official show date is edited.
- **Portfolios with real photos** and contact modals for practitioners and companies.
- **Advisor chat that stays open after the build** for questions on workflow, remaining budget and permits.
- **Cultural Development Fund report and funding request**, drafted from the project and team, then reviewed and edited by the owner.

## Architecture

```mermaid
flowchart LR
    U([Project owner]) --> C[Clarifier]
    C --> R[Requirements]
    R --> P[Parallel Retrieval]
    P --> S[OR-Tools Solver]
    S --> K[Coordinator / Code Check]
    K --> E[Explainer]
    E --> A[Advisor]
    A <--> U
    U -. "What-If / decline / pin" .-> S
```

| Stage | Role |
|---|---|
| **Clarifier** | Extracts project facts, checks fund fit, and asks for missing details one at a time |
| **Requirements** | Turns the project into roles, phases and time windows, guided by a playbook per sector |
| **Parallel Retrieval** | Searches candidates for all needs together: embedding search, then one batched cross-encoder pass |
| **OR-Tools Solver** | Chooses the best valid team, finds backups, and diagnoses infeasible cases |
| **Coordinator / Code Check** | Verifies budget, availability and explanations in plain code, not with the LLM |
| **Explainer** | Writes the reason for each selection from verified facts |
| **Advisor** | Answers follow-up questions using the current project and team |

The LLM handles language; the solver and code checks handle decisions that must be correct. LLM outputs are validated against Pydantic schemas, and each agent has a deterministic fallback, so the app also runs without an API key.

### Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic |
| LLM | Gemini 2.5 Flash through an OpenAI-compatible endpoint |
| Optimization | Google OR-Tools (CP-SAT) |
| Retrieval | Local, offline Sentence-Transformers (`multilingual-e5-small`) and cross-encoder reranking (`mmarco-mMiniLMv2-L12-H384-v1`) |
| Data | SQLite, YAML sector playbooks |
| Frontend | Vanilla JS, Tailwind CSS |
| Hosting | Vercel (static frontend, and the backend as a Docker image) |

<details>
<summary><b>Project structure</b></summary>

```text
src/wasl/
  agents.py         Clarifier, Requirements, Explainer, Advisor and code checks
  orchestrator.py   session state machine: clarifying -> needs_review -> built | infeasible
  retrieval.py      embeddings, reranking and candidate scoring
  solver.py         CP-SAT team assignment, backups and concessions
  deadlines.py      permit, availability and show-day alerts
  i18n.py           Arabic / English translation of the data
  api.py            FastAPI endpoints
  static/           frontend and portfolio photos
data/playbooks/     roles, phases and permits per sector
scripts/            setup, seeding, demos and deployment
tests/              unit, API and end-to-end tests
```

</details>

## Quick start

Requires **Windows**, **Python 3.12** (with the `py` launcher) and **Git**. The setup script and `.env.example` use fixed paths, so clone to `D:\AgentX\wasl`.

**1. Clone and set up**

```powershell
git clone https://github.com/Khaledkm4/AgentX-Wasl.git D:\AgentX\wasl
cd D:\AgentX\wasl
powershell -ExecutionPolicy Bypass -File scripts\setup_d_only.ps1
```

**2. Configure**

```powershell
Copy-Item .env.example .env
notepad .env
```

- Set `WASL_ALLOW_DOWNLOAD=1` for the first run, so the two local models can be downloaded. Set it back to `0` once the app has started, and the models load offline from then on.
- Set `LLM_API_KEY` to use Gemini 2.5 Flash (OpenRouter by default). Leave it empty to run on the deterministic fallbacks.

**3. Seed the demo database**

```powershell
.cache/venv/Scripts/python.exe scripts/seed_db.py
```

**4. Run the tests**

```powershell
.cache/venv/Scripts/python.exe -m pytest -q
```

Add `-m "not e2e"` to skip the end-to-end search and solve tests.

**5. Start the app**

```powershell
.cache/venv/Scripts/python.exe -m uvicorn wasl.api:app --app-dir src --port 8000
```

The models load before the server starts answering, which can take a couple of minutes. Then open **http://localhost:8000**. On a machine with 8 GB of RAM, don't run the tests and the server at the same time: each loads its own copy of the models.

<details>
<summary><b>Deployment</b></summary>

- **Frontend** (Vercel project `wasl`): redeploys on every push to `main` and proxies `/api/*` to `WASL_API_URL`.
- **Backend** (Vercel project `wasl-api`, built from the `Dockerfile`): redeployed by `.github/workflows/deploy-backend.yml` when backend files change on `main`. It needs the repository secret `VERCEL_TOKEN`; without it the run fails and nothing is deployed.

To deploy the backend by hand (needs the Vercel CLI in `.cache/vercel-cli`, logged in to the team):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\deploy_backend.ps1
```

This deploys the last commit and then checks `/api/health`. Add `-DryRun` to list the files without uploading.

</details>

## Team

- **Khaled Almuqbil**
- **Nawaf Alsaab**
- **Osama Almuzairi**

---

<sub>Wasl is a hackathon prototype and not an official Cultural Development Fund service. Practitioners, companies and contact details are synthetic demo data, and funding applications are not actually sent to the fund.</sub>
