# Check each partner report seconds after it's submitted (Airtable)

This file is for the Programs team at MCFB. It sets up a check that runs inside the Airtable base you already use. Partners keep the same form and the same link.

## What it does

When a partner submits the monthly report form, the script checks the numbers with five simple rules:

1. Households can't be more than people.
2. The age groups should add up to people served.
3. No count may be zero, negative or a fraction.
4. People by ZIP should add up to people served (if you keep ZIP rows in this base).
5. People per household must make sense (1.2 to 8). Over 8, it suggests the likely typo, e.g. "Did you mean 1,894?"

If anything looks wrong, it ticks **Needs review**, writes a plain note in **Check notes**, and writes a friendly email in **Draft email** that echoes the partner's own numbers back. **It never sends anything.** A staff member reads the draft, edits it if needed, and ticks **Send**.

These are the same rules the staff checker uses. On the Impact Lab sample, these five catch all 8 planted arithmetic mistakes, with no false flags (`node airtable/check_on_submit.test.js`). Missing reports, duplicates and late reports need the whole month's list, so they stay in the staff checker.

## Set it up (about 15 minutes)

1. In the partner reports table, add three fields: **Needs review** (checkbox), **Check notes** (long text) and **Draft email** (long text). Add a **Send** checkbox too.
2. Automations, then **Create automation**. Trigger: **When a form is submitted**, and pick the partner report form.
3. Action: **Run a script**. Add an input variable named `recordId` and set it to the trigger's **Airtable record ID**. Paste in `check_on_submit.js`. If your field or table names differ, change them in `CONFIG` at the top.
4. Test it with a made-up submission, then turn the automation on.
5. Optional, for sending: create a second automation. Trigger: **When a record matches conditions**, with *Send is checked*. Action: **Send email** to the partner's contact, with the body set to the **Draft email** field.

## What you need to know

- **Plan:** "Run a script" needs a paid Airtable plan. It isn't on Free or in the Team trial. Team is about $12 per user per month with Airtable's nonprofit discount. Free also can't email outside addresses.
- **Emails come from Airtable** (`via Airtable`), not from an MCFB address, so tell partners to expect them.
- **Fixes:** a partner who fills in the form again makes a second record. That's why the draft asks partners to reply with the right number instead, and staff fix the record. The staff checker also flags resubmissions.
- **Nothing about a person is read.** The script reads only the report's totals.
