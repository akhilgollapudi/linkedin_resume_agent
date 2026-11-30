# LinkedIn Job → Tailored Resume Agent

This version uses a user-assisted browser session. It does not hardcode a job title, company, or job ID.

## Main workflow

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
cp data/master_resume.example.json data/master_resume.json
python main.py
```

Replace the placeholder contents of `data/master_resume.json` with Akhil's resume. The Divya profile is stored locally as `data/divya_resume.json`; that file is generated from her supplied PDF and is intentionally ignored by Git. Akhil's profile is the default; choose Divya explicitly with `--profile divya`. `.env`, both private resume files, and locally captured LinkedIn job history are ignored by Git; do not commit credentials or personal resume data.

To generate a resume directly from a Word job description without opening LinkedIn, pass `--jd`:

```bash
python main.py --jd "/Users/akhilgollapudi/Downloads/Agentic-AI-Engineer-JD.docx"
```

The `.docx` is used as the JD, its filename supplies the role title, and the resume is tailored using Akhil's profile by default. Use `--profile divya` to select the other profile. Output files are saved under the normal `output/` directory.

1. A persistent local Chromium profile opens at LinkedIn Jobs.
2. Sign in manually if needed. The script does not collect your password.
3. If the URL supplied with `--url` includes a selected job (`currentJobId` or `/jobs/view/<id>`), that requested job is processed on load, even if LinkedIn redirects during sign-in. For a general `/jobs/` URL, the app ignores any remembered job on the landing page and waits for you to select one after login. Later selections are detected through the click or LinkedIn's `currentJobId` change.
4. The selected job's title, company, ID, URL and visible description are checked for stability before processing; incomplete descriptions are rejected.
5. A local keyword relevance score is calculated; selected jobs are not rejected by this heuristic.
6. Existing projects and skills are reordered by relevance.
7. The match report maps JD statements to the closest existing resume evidence and marks unsupported statements as gaps.
8. A distinct-JD-keyword coverage score is calculated; it is a transparent vocabulary coverage heuristic, not an ATS score or hiring probability.
9. If an LLM provider key is configured, the app tailors the summary, rewrites/reorders existing experience bullets in batches of five, and generates up to two JD-based responsibility bullets. It defaults to Google's direct Gemini API using `gemini-3.5-flash-lite`, with a 90-second request timeout. On rate limits and temporary server overloads, Gemini requests try `gemini-3.6-flash` and then `gemini-3.1-flash-lite` by default; set `GEMINI_FALLBACK_MODELS` to customize this comma-separated list. OpenRouter is not used. `LLM_PROVIDER=groq` remains an optional alternative. The complete JD is supplied to the prompts. Gemini is asked to identify the role's highest-priority requirements and responsibilities, explicitly connect each relevant experience bullet to the closest requirement, and use JD terminology where accurate. The summary leads with the strongest role fit; proposed bullets should address supported gaps. Frequency-ranked keywords are hints, not a checklist. Empty or incomplete summaries fall back to complete resume evidence; provider failures are recorded in the match report. JD additions are capped to preserve the two-page output target and marked in the report. Without a configured provider key, source bullets remain unchanged and are locally reordered by relevance.
10. A two-page PDF, tailored JSON, job description and match report are saved under `output/<company>_<role>_<jobid>/`; the PDF uses the recruiter-friendly `<Candidate_Name>_Resume.pdf` filename.
11. The job is saved to `data/jobs.csv` and SQLite history.
12. After each job finishes, the browser remains open and the terminal reports that it is ready for another job selection. During generation, type `q` and press Enter to cancel that job while keeping LinkedIn monitoring active. Cancellation takes effect after any in-flight LLM request returns. Press Ctrl+C only when you want to exit the monitor.

## LLM use

To use the direct Gemini API, get a key from [Google AI Studio](https://aistudio.google.com/apikey), set `GEMINI_API_KEY` in `.env`, and keep `LLM_PROVIDER=gemini` (the default). The default model is `gemini-3.5-flash-lite`; override it with `GEMINI_MODEL`. Requests go directly to Google's OpenAI-compatible Gemini endpoint, not through OpenRouter. If a request is rate-limited or the provider is temporarily overloaded, the app tries the configured models in `GEMINI_FALLBACK_MODELS` (default: `gemini-3.6-flash,gemini-3.1-flash-lite`). If all configured models fail, the operation records the error and uses its existing local/source-evidence fallback; model failover cannot overcome a project-wide quota limit. Gemini Flash models are Google's hosted proprietary models, not open-source models. Quotas and billing depend on your Google AI Studio account and selected model. To use Groq instead, set `LLM_PROVIDER=groq` and configure `GROQ_API_KEY` plus optional `GROQ_MODEL`. The selected model automatically tailors supported experience and generates JD-based responsibility bullets for inclusion without a per-job prompt. Generated additions are marked as AI-generated in the match report. The model must not introduce unsupported metrics, technologies, employers, or dates. If the LLM is unavailable or validation fails, original bullets are retained and locally reordered. Project ordering and skills are tailored per job; the candidate's existing headline is preserved. The reported local match percentage is a keyword-overlap heuristic, not an ATS score; no prompt can guarantee a 100% ATS match or hiring outcome. Always review the generated PDF for factual accuracy.

Without an API key, the pipeline still works: it reorders existing experience and skills using local JD vocabulary matching and creates the PDF without generating JD-only additions.

## Commands

```bash
python main.py
python main.py --url "https://www.linkedin.com/jobs/search/?keywords=AI"
python main.py --jd "/path/to/job-description.docx"
python main.py --profile divya --jd "/path/to/job-description.docx"
python main.py process-csv
```

`process-csv` displays complete records in `data/jobs.csv` and prompts you to select and confirm one job. In the browser workflow, no job menu or second ID prompt is needed: clicking a job starts processing it automatically. Press Ctrl+C in the terminal to stop monitoring.

## LinkedIn safety and reliability

The browser profile is stored locally in `browser_profile/`; do not share that directory or the browser session. Sign in yourself. If LinkedIn presents a security check, complete it manually; the collector stops if a challenge remains. Do not use this tool to bypass access controls or automate applications.

LinkedIn changes its page structure periodically. If the selected job description or title cannot be extracted, no PDF is generated; inspect the selected job panel and retry the click. Location may be blank when LinkedIn does not expose it reliably.

## Output integrity

- `data/master_resume.json` is the master source and is never modified by tailoring.
- Each job gets its own output folder.
- PDF generation requires exactly two pages; if the layout exceeds two pages, the PDF is not retained and the error is printed.
- JD keyword coverage is the percentage of distinct high-frequency JD terms also found in the resume, after filtering common words. It is not an ATS score or hiring probability; real ATS ranking depends on the employer's system and configuration.
- Human review is required before submitting any resume.
