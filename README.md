# Monthly partner report check

**Team:** Zero Waste (solo entry)
**Problem:** Sensitive records (track A: monthly partner reports)
**Built at:** Houston Claude Code Impact Lab, December 12, 2026

**Try it now (no install):** [Partner report check, interactive version](https://claude.ai/artifact/7HWawBr1UKyaKBaTgxTrp1) · **On your phone:** [the partner's November report form](https://claude.ai/artifact/S823Ptu6mJbd935NDWC7DN)

## In one line

For the Programs Manager at Montgomery County Food Bank: catch missing and mistyped partner reports, with a reason and a next step for each, before the monthly totals go to leadership, Houston Food Bank, Feeding Texas and Feeding America.

## Who it's for

The **Programs Manager**, with the Programs Facilitator who chases partners. Each month about 90 partners report households, people, ages, veterans, ethnicity and people by ZIP. Some report through an Airtable form, some through Link2Feed and a few on paper. Today staff keep a checklist of who has reported and check every number by eye. A typo like 189,400 for 1,894 can slip into the leadership total. With this tool they open one list each morning in the first week of the month. It shows who hasn't reported, which numbers can't be right, what the right number probably is, and a friendly reminder to send.

## What it does

It reads the same exports staff already pull (Airtable reports, people by ZIP, the expected-reports checklist, Link2Feed visits) and runs fixed checks on them: missing reports, duplicates, extra zeros, swapped households and individuals, ages, ethnicity or ZIP counts that don't add up, out-of-area ZIPs, blanks that should be 0, distributions dated on a day nothing is scheduled (like Thanksgiving), and late or wrong-month reports. Each flag says what we saw, why it matters and what to do. It doesn't jump to conclusions. When households is bigger than people, it uses the age bands to work out which number is the typo. It only treats a report as a duplicate when it comes from the same partner, and it flags a resubmitted report so it isn't counted twice. It also gives totals two ways: as entered, and with the flagged reports set aside. Both kinds of totals say how many reports were held or missing. People counts are labeled as visits, because Houston Food Bank's survey asks for unduplicated people. It counts **different people per ZIP** (not visits) from de-identified Link2Feed visits, and hides counts under 5. That covers only the 19 Link2Feed partners, so treat it as a sample, not the whole county.

## Catching typos earlier: on the phone and in Airtable

- **Partner phone form (demo).** [Open it on your phone](https://claude.ai/artifact/S823Ptu6mJbd935NDWC7DN) (also `partner-form.html`, and "See the partner's side" in the browser version). It runs the same checks while the partner types: *"4,620 people across 168 households (28 per household). Did you mean 462? Your age groups add up to that."* The hints only ask and never block Send. On Send, the partner gets a receipt that echoes their numbers back, and "See what staff see" shows the report in the staff review list with its flags. **What's faked: the save.** Reports are kept on that device only (browser storage). A real version would save to MCFB's Airtable through a small server, because an Airtable key can't sit in browser code.
- **Paper reports: staff drop a photo.** In the browser version, staff tick "I looked at this photo: no neighbor names, addresses or sign-in sheets", then drop one photo (JPG/PNG, no PDFs). Claude reads the numbers into a form beside the photo, outlines where each number came from, marks the ones it isn't sure of, and refuses a photo that isn't a report or shows a person's details. The same checks run, and nothing is added until staff press Submit. Try it with the made-up sample form (`assets/sample-paper-report-P-010.jpg`, with a typo in it). **What's faked:** on copies where Claude isn't available (the repo's `artifact.html` opened as a file), the sample photo uses a saved reading instead of a live one.
- **Airtable after-submit check (ready to paste).** [`airtable/check_on_submit.js`](airtable/check_on_submit.js) runs inside MCFB's existing Airtable base whenever a partner submits the current form. It applies five simple rules, ticks *Needs review*, and writes a note and a draft email. **It never sends anything:** staff tick *Send*. On the sample it catches all 8 planted arithmetic mistakes, with no false flags (`node airtable/check_on_submit.test.js`). Setup steps and plan requirements (it needs a paid Airtable plan) are in [`airtable/README.md`](airtable/README.md).
- **Receipts.** Every clean report gets a receipt draft that echoes the partner's numbers back. It's a free last chance to catch a typo.
- **Month over month (code path only).** When last month's reports file is in `data/`, a swing of more than 50% is flagged. The pack has no earlier month, so there are no demo numbers, but a test covers it.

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
- The partner phone form: live checks, never-blocking Send, the receipt, and the report showing up in the staff list on the same device.
- Thresholds (people per household, how far a total may be off, due dates, which partner types are one-person households) live in `config/org.yaml`. Staff can change them without touching code.

**Faked or stubbed for the demo:**

- All data is the Impact Lab's invented sample data. No real partner, neighbor or report.
- No live connection to Airtable or Link2Feed: it reads exports, by design.
- The phone form's save: reports stay in that device's browser storage. A judge's report won't reach another person's staff view.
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

- Staff snap a photo of a paper report, Claude fills in the boxes, and the photo stays attached for checking. Staff-side only, never photos texted in by partners, since those might include sign-in sheets with names.
- Scheduled reminders and receipts through Airtable automations, with staff approving each one first.

1. A check that compares each partner with its own last few months, to catch quieter typos. Also, match the Link2Feed numbers pasted into Airtable against Link2Feed itself, and fill in the people-by-ZIP rows for the 19 Link2Feed partners (none of their reports have ZIP rows today) from that same export. We didn't build either one yet: in the sample data the visits file isn't built to match the pasted totals (for one partner, 4,774 people reported vs. 656 in the visits), so a cross-check would flag every Link2Feed partner.
2. Fill in Houston Food Bank's survey and ZIP file formats directly from the ready-to-send totals.

In the end, every partner should be on intake software that counts unduplicated people. This tool is the bridge until then.

## Team

- Ryan: product, problem framing and every decision; built with Claude Code

## Extras

`extras/mailed_check_matcher.py` is a side experiment on track B (matches mailed checks to donor IDs locally, never calls Claude). It's not part of this entry. Run it with `streamlit run extras/mailed_check_matcher.py`.
