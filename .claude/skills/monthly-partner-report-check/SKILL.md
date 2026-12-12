---
name: monthly-partner-report-check
description: Run MCFB's monthly partner report check on this month's exports and hand the Programs Manager a review list, ready-to-send totals and reminder drafts. Use in the first week of the month, or when asked to check partner reports.
---

# Monthly partner report check

For the Programs Manager at Montgomery County Food Bank. It runs before totals go to leadership on the 8th.

## Steps
1. Ask for this month's exports. Put them in `data/`, or point to them:
   - Airtable partner reports (one row per report)
   - People by ZIP for those reports
   - The expected-reports checklist (who owes what this month)
   - Optional: the Link2Feed visit export with person IDs replaced by random keys. **Never accept names, addresses or raw Link2Feed client IDs.** If a file has them, stop and ask for a de-identified export.
2. Load the files and check the column matches: `python -m common.importer partner_reports reports data/<file>.csv`. Fix any wrong match in `mappings/partner_reports.reports.json`.
3. Run the check: `streamlit run app.py`, or in Python:
   ```python
   from kits.partner_reports import checks
   p = checks.load_pack(); f = checks.run_checks(p)
   t = checks.totals(p, f)
   ```
4. Give the Programs Manager:
   - The **Fix before sending** flags first, each with what was seen and what to do
   - Who hasn't reported, and which of those are Link2Feed partners whose numbers staff can pull themselves
   - Ready-to-send totals, with the note on held and missing reports. Say that people counts are visits, not unduplicated people.
   - Reminder drafts for each partner with an issue. **They are drafts: staff send them.**
5. Download the Excel review sheet from the app for the record.

## Never
- Change a partner's numbers yourself. Suggest the fix and let staff confirm with the partner.
- Send anything to a partner.
- Put personal data into Claude or the repo.
