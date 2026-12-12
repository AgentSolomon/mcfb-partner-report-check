# Context for Claude

This repo is the **monthly partner report check** for Montgomery County Food Bank (MCFB), built at the Houston Claude Impact Lab on Dec 12, 2026 (problem 4A: sensitive records).

**Owner:** the Programs Manager, who runs it in the first week of each month before totals go to leadership on the 8th, then to Houston Food Bank, Feeding Texas and Feeding America.

## What it does
It reads monthly partner report exports (Airtable), people by ZIP, the expected-reports checklist, and de-identified Link2Feed visits. It flags missing and mistyped reports with a reason and a next step, gives ready-to-send totals, and counts different people per ZIP.

## Rules that must not change
- **Math in code, words from Claude.** Every flag comes from a rule in `kits/partner_reports/checks.py`. Claude only writes the summary and reminder drafts (`summary()`, `reminder()`), from flag counts and partner IDs. Never let Claude decide a flag or a number.
- **No personal data to Claude or into this repo.** Reports are totals. Visits use random keys. ZIP counts under `small_cell` (5) are hidden in anything shared. No donor or neighbor names, ever.
- **A person approves everything.** Output is a review list, drafts and files. Nothing writes back to Airtable, Link2Feed, Primarius or Raiser's Edge, and nothing is sent automatically.
- **Thresholds live in `config/org.yaml` under `partner_reports`**, not in code.

## Map
- `app.py`: the Streamlit app (`streamlit run app.py`)
- `kits/partner_reports/checks.py`: loading, every check, scoring, totals, Claude words
- `kits/partner_reports/people.py`: unique people per ZIP from visits
- `kits/partner_reports/schema.py`: expected columns and aliases (so real exports with other headers still load)
- `common/importer.py`: column matching (aliases, then fuzzy, then Claude), saved to `mappings/`
- `common/claude.py`: the only place that calls the API; returns None offline, so everything has a template fallback
- `artifact.html`: a browser-only version with the same checks in JavaScript. Keep the two in step when a rule changes.
- `data/`: the Impact Lab's invented sample data. `data/answer-keys/` is for scoring only.

## Bonus: mailed check matcher (4B)
`kits/check_match/match.py` and `pages/1_Mailed_check_matcher.py`. It handles donor names, so it **must never call Claude** or send data anywhere. Keep it plain local Python. Its output is IDs only. Thresholds are in `config/org.yaml` under `check_match`; tests are in `tests/test_check_match.py`. After changing a 4B rule, run `python tools/build_check_pack.py` to refresh the numbers embedded in `artifact.html`.

## Adding a check
1. Add it in `run_checks()` with `_flag(rows, r, check, severity, what_we_saw, why_it_matters, what_to_do)`. Severity is `FIX` (held out of totals), `CHECK` or `NOTE`.
2. Put any threshold in `config/org.yaml`.
3. Add a test in `tests/test_checks.py` that mutates one sample report and asserts the flag, and confirms the score shows 0 extra flags.
4. Mirror it in `artifact.html` (`runChecks`).

Run `python -m pytest -q` before committing. Never commit an API key: use `ANTHROPIC_API_KEY` in the environment.
