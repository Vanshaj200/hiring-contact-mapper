# Plan (agreed in Phase 2)

| Decision | Choice |
|---|---|
| Interface | CLI + web dashboard (FastAPI API + static page). Not Streamlit (sleeps on free tier). |
| Storage | `data/tracker.csv` is source of truth; optional Google Sheets push/pull via service-account creds from env (never committed). |
| JD input | Paste text/file; optional fetch from Greenhouse public Job Board JSON only. Lever deferred until official docs/terms confirmed. |
| Parser | Rule-based default. Optional LLM via provider abstraction: Anthropic, Groq, NVIDIA NIM, DeepSeek, Ollama. Env-var keys, opt-in flag, public JD text only. |
| Deploy | Vercel Hobby (free). Serves fictional sample data only. |

## Architecture
`hcm/parser.py` JD signals -> predicted manager title + reasoning
`hcm/search.py` generates X-ray/Boolean strings + source checklist (never executes searches)
`hcm/verify.py` normalise, rapidfuzz dedupe, confidence rules, rejected-leads count, report (md + csv)
`hcm/jd_fetch.py` Greenhouse public JSON only
`hcm/llm.py` optional provider-agnostic LLM refinement
`hcm/sheets.py` optional Google Sheets sync
`hcm/cli.py` entry point; `verify.py` root wrapper kept for compatibility
`api/index.py` + `public/index.html` Vercel dashboard

## Rules
Public info only; no LinkedIn automation; no personal emails/phones (verifier rejects them); sample data fictional; no invented metrics.

## Note
The original scaffold (tracker.csv, verify.py, README) was not present in the environment; it was rebuilt from the specified column spec.
