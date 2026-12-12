# Monthly partner report check

**Team:** TEAM NAME
**Problem:** Sensitive records (track A: monthly partner reports, plus a track B bonus: mailed checks)
**Built at:** Houston Claude Code Impact Lab, December 12, 2026

**Try it now (no install):** [Partner report check, interactive version](https://claude.ai/artifact/7HWawBr1UKyaKBaTgxTrp1)

## In one line

For the Programs Manager at Montgomery County Food Bank: catch missing and mistyped partner reports, with a reason and a next step for each, before the monthly totals go to leadership, Houston Food Bank, Feeding Texas and Feeding America.

## Who it's for

The **Programs Manager**, with the Programs Facilitator who chases partners. Each month about 90 partners report households, people, ages, veterans, ethnicity and people by ZIP. Some report through an Airtable form, some through Link2Feed and a few on paper. Today staff keep a checklist of who has reported and check every number by eye. A typo like 189,400 for 1,894 can slip into the leadership total. With this tool they open one list each morning in the first week of the month. It shows who hasn't reported, which numbers can't be right, what the right number probably is, and a friendly reminder to send.

## What it does

It reads the same exports staff already pull (Airtable reports, people by ZIP, the expected-reports checklist, Link2Feed visits) and runs fixed checks on them: missing reports, duplicates, extra zeros, swapped households and individuals, ages, ethnicity or ZIP counts that don't add up, out-of-area ZIPs, blanks that should be 0, distributions dated on a day nothing is scheduled (like Thanksgiving), and late or wrong-month reports. Each flag says what we saw, why it matters and what to do. It doesn't jump to conclusions. When households is bigger than people, it uses the age bands to work out which number is the typo. It only treats a report as a duplicate when it comes from the same partner, and it flags a resubmitted report so it isn't counted twice. It also gives totals two ways: as entered, and with the flagged reports set aside. Both kinds of totals say how many reports were held or missing. People counts are labeled as visits, because Houston Food Bank's survey asks for unduplicated people. It counts **different people per ZIP** (not visits) from de-identified Link2Feed visits, and hides counts under 5. That covers only the 19 Link2Feed partners, so treat it as a sample, not the whole county.

## Bonus: mailed check matcher (track B)

The CEO named holiday check entry as a major pain point, and he won't let donor names go to the cloud. So the second page of the app (`pages/1_Mailed_check_matcher.py`, code in `kits/check_match/`) matches each scanned check to a donor ID **on the staff member's own computer**. It uses the barcode, the donor ID printed on the slip, or the full name and ZIP. **Nothing on that page calls Claude.** A check goes into the Raiser's Edge gift file (IDs only) only when every test passes. Everything else goes to a person with the reason and up to three candidate donor IDs to look up, so the reviewer isn't anchored on one guess. A check scanned twice (same number, payer and amount) is held for a person. A deposit totals view splits each batch into ready and for-a-person dollars, to tie out against the bank deposit slip. Notes on the slip become follow-ups, such as "restricted to the Backpack program" or "asks for email instead of mail".

On the pack's 120 checks, 71 are ready to import and all 71 are correct. Amounts (the written amount wins) and appeals are right on all 120. The best guess is right for 95 of 120. Every miss is a new donor, a name change or a trust, and all of them are in the person queue. We checked these numbers against the 4B answer key while building, and changed one rule after seeing the results: a surname match with no first-name match is now treated as a likely new donor. Later we also stopped calling checks from a family trust "new donors": a trust has no first name, so a missing first name is no longer a mismatch. If one donor with that surname lives in the ZIP it's a medium match for a person to confirm; if many do, it's marked for a lookup instead of guessed. Matching thresholds live in `config/org.yaml` under `check_match`.

**Owner:** a Development Coordinator, with Accounting for the deposit.

## How to try it

**No install:** open the [interactive version](https://claude.ai/artifact/7HWawBr1UKyaKBaTgxTrp1). You can change a number on any report to watch a flag appear, tune the thresholds, or drop in your own CSVs.

**Full app (Python 3.11+):**

1. `python -m venv .venv && source .venv/bin/activate` (Windows: `.venv\Scripts\activate`)
2. `pip install -r requirements.txt`
3. Optional, for Claude-written summaries and reminders: `export ANTHROPIC_API_KEY=...` (never commit it). Without a key, it uses plain templates and everything else works.
4. `streamlit run app.py`
5. To use a new month, replace the CSVs in `data/` with that month's exports, or upload them in the sidebar. Column names don't have to match exactly. The importer matches them and lets you fix the matches.

`python -m pytest -q` runs the tests.

## What's real and what's faked

**Works today:**

- Every check, the review list, the two kinds of totals, the ZIP file, unique people per ZIP, reminder drafts, and the Excel review sheet download, all on the pack's sample files.
- The interactive version runs the same checks in the browser, and its counts match the Python app.
- Thresholds (people per household, how far a total may be off, due dates, which partner types are one-person households) live in `config/org.yaml`. Staff can change them without touching code.

**Faked or stubbed for the demo:**

- All data is the Impact Lab's invented sample data. No real partner, neighbor or report.
- No live connection to Airtable or Link2Feed: it reads exports, by design.
- Reminder drafts are copied and sent by staff. Nothing is sent automatically.
- We had another Claude session red-team the checker by mutating the data. It found confident wrong answers: a household typo called a swap, matching across partners, double-counted resubmissions, and silent zeros or negative numbers. All four are fixed, and the tests cover them.
- The answer key is used only for the score screen. Honest disclosure: we saw the answer key partway through the build. **Our first run caught 13 of 15.** We looked at the two misses after checking the key: a blank that should be 0, and a mobile market dated on Thanksgiving. We added a check for each, and it **now catches 15 of 15, with 0 flags on reports the key says are fine.** The holiday list is in `config/org.yaml` (`closed_dates`), and the blank check can be turned off there (`flag_blank_counts`).

**Data:** the event's sample files in `data/` (problem 4A plus the shared partner and ZIP lists). Answer key in `data/answer-keys/`.

## How it works

- **Math in code, words from Claude.** Every flag comes from a written rule in `kits/partner_reports/checks.py`, so the same files always give the same flags, whoever runs it. Claude writes only the short summary for the Programs Manager and the reminder drafts, working from flag counts and partner IDs. It never decides a flag or a number.
- **Nothing about a person goes to Claude.** Reports are totals. Visits use random keys. ZIP counts under 5 are hidden in anything shared.
- **Column matching.** `common/importer.py` maps real export headers to the expected fields: known names first, then near matches, then Claude if needed. The mapping can be reviewed and saved.

Score on the pack's planted mistakes: the first run caught **13 of 15**. After we added checks for the two misses (see above), it catches **15 of 15**, with **0 flags on reports the key says are fine**. Late submissions and notes don't count as catches.

## What the food bank would need to use this

- Monthly: the Airtable export of partner reports and the people-by-ZIP table, the expected-reports checklist staff already build, and a Link2Feed visit export with person IDs replaced by random keys.
- A named owner: the Programs Manager runs it in the first week of each month, before totals go to leadership on the 8th.
- A laptop with Python, or the browser version. Claude is optional.
- For MCFB's own Claude: `CLAUDE.md` explains the code and its rules, and `.claude/skills/monthly-partner-report-check/` is a skill that walks a monthly run end to end.
- MCFB's agreement on which fields may go into Claude. As built, only flag counts and partner IDs do.

## What we'd build next

1. A check that compares each partner with its own last few months, to catch quieter typos. Also, match the Link2Feed numbers pasted into Airtable against Link2Feed itself.
2. Fill in Houston Food Bank's survey and ZIP file formats directly from the ready-to-send totals.

In the end, every partner should be on intake software that counts unduplicated people. This tool is the bridge until then.

## Team

- NAME, ROLE
