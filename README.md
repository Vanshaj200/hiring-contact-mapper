# Hiring Contact Mapper

Research workflow and tooling for identifying the hiring manager, recruiter and relevant leaders behind tech job postings from **public information only**, verifying each finding across multiple sources, and logging results in a tracker.

All data committed to this repo is **fictional**. Real research data is not stored here.

## Problem

Job postings rarely name who is hiring. Finding the right person means reading the JD for team, seniority and reporting clues, checking public company pages, and cross-verifying before logging a contact. Done ad hoc, this produces duplicates, unsourced guesses and inconsistent confidence.

## Method

1. **Parse the JD**: extract function, team, seniority, location, "reports to" / "partner with" clues and recruiter tags; predict the likely hiring-manager title with written reasoning (rule-based; optional LLM refinement).
2. **Generate searches**: Boolean / X-ray Google query strings (standard [Google search operators](https://support.google.com/websearch/answer/2466433): quotes, `OR`, `site:`) and a public-source checklist per posting. Queries are only generated; a person runs them manually.
3. **Log and verify**: record each lead with up to three sources. Rules enforced by the verifier:
   - `Verified` requires 2+ independent sources (same-site URLs count once) and non-low confidence.
   - Confidence suggestion: **high** = 2+ independent sources including a first-party one; **medium** = 2+ sources or one first-party; **low** otherwise.
   - Required fields, valid enums, and rejection of anything that looks like an email or phone number.
   - Fuzzy duplicate detection (RapidFuzz) within the same company; rejected leads are counted, not deleted.
4. **Report**: markdown and CSV summaries.

Design notes and sources: [docs/research.md](docs/research.md). Agreed scope: [docs/plan.md](docs/plan.md).

## Architecture

```mermaid
flowchart LR
    JD[JD text / public Greenhouse JSON] --> P[parser.py<br/>signals + predicted title]
    P -. optional .-> L[llm.py<br/>Anthropic / Groq / NVIDIA / DeepSeek / Ollama]
    P --> S[search.py<br/>X-ray queries + checklist]
    S --> H((Human runs queries manually))
    H --> T[(data/tracker.csv)]
    T <--> G[sheets.py<br/>optional Google Sheets]
    T --> V[verify.py<br/>validate, dedupe, confidence]
    V --> R[reports/summary.md + .csv]
    P --> A[api/index.py FastAPI]
    T --> A
    A --> D[public/index.html dashboard on Vercel]
```

## How to run (Windows PowerShell)

```powershell
git clone https://github.com/Vanshaj200/hiring-contact-mapper.git
cd hiring-contact-mapper
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Parse a JD (paste into a file, or use a public Greenhouse job URL)
python -m hcm.cli parse --file jd.txt --title "Senior Backend Engineer"
python -m hcm.cli parse --url https://boards.greenhouse.io/<board>/jobs/<id>
python -m hcm.cli parse --url https://jobs.lever.co/<site>/<posting-id>

# Generate search queries and a source checklist (does not search anything)
python -m hcm.cli search --file jd.txt --company "Acme Robotics" --domain acme.com

# Validate the tracker and write reports/summary.md + summary.csv
python verify.py

# Tests and lint
pytest -q
ruff check .
```

Optional LLM refinement (off by default; sends public JD text only). Set one key for the session:

```powershell
$env:GROQ_API_KEY = "<your key>"      # or ANTHROPIC_API_KEY, NVIDIA_API_KEY, DEEPSEEK_API_KEY
python -m hcm.cli parse --file jd.txt --llm groq
python -m hcm.cli parse --file jd.txt --llm ollama --model llama3.1   # local, no key
```

Optional Google Sheets sync (`pip install gspread`; service-account JSON stays outside the repo and the sheet must be shared with that service account):

```powershell
$env:GOOGLE_APPLICATION_CREDENTIALS = "C:\path\to\service-account.json"
python -m hcm.cli sheets push --sheet-id <SHEET_ID>
python -m hcm.cli sheets pull --sheet-id <SHEET_ID>
```

Local dashboard: `pip install uvicorn`, then `uvicorn api.index:app --reload` and open the page in `public/index.html` after pointing it at the API, or deploy to Vercel (below).

### Deploy dashboard (Vercel free Hobby tier)

```powershell
npm i -g vercel
vercel login
vercel --prod
```

The hosted app serves only the fictional sample data and does not expose LLM mode (so no keys live there).

## Ethics

- Public information only. No LinkedIn scraping, login or browser automation, and no automation against any site whose terms forbid it.
- Search helper generates strings only; a human runs them and reads results.
- JD fetching is limited to the documented public JSON endpoints of Greenhouse and Lever (published postings only). Otherwise paste the text.
- Personal emails and phone numbers are never stored; the verifier flags them as errors.
- A contact is a professional role at a company, not a target for harassment. Names are logged only to support legitimate, professional outreach.
- Predicted titles are heuristics, not facts. Nothing is "Verified" without 2+ independent sources.

## Results

Fill from the real tracker (the committed sample is fictional and not a result):

| Metric | Value |
|---|---|
| Postings researched | [X] |
| Contacts logged | [X] |
| Verified (2+ sources) | [X] ([X]%) |
| Rejected leads | [X] |
| Hiring manager identified | [X]% |
| Recruiter identified | [X]% |
| Average time per posting | [X] min |
| Parser top-1 title match vs. confirmed manager | [X]% |

## Limitations

- The parser handles English JDs only. It was exercised on ten varied fictional JDs; real postings will contain phrasings it misses, so treat predictions as leads.
- Duplicate detection flags near-matches such as "John Smith" / "John Smyth" for review; it does not merge anything.
- Rule-based parser favours explicit text; heuristic predictions are one-to-two-levels-up guesses.
- Independence of sources is approximated by registrable domain.
- Lever and Greenhouse fetchers read one posting per call from their public JSON APIs; no bulk crawling is implemented.
