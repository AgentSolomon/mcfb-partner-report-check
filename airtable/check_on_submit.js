// MCFB monthly partner report check, run inside Airtable.
//
// Automation:  Trigger "When a form is submitted" (the partner report form)
//              Action  "Run a script" (paste this file), input variable recordId = the trigger's record ID
// It never emails anyone. It marks the record "Needs review" and writes a plain-language note and a
// draft email into fields. Staff read the draft, edit it, and tick "Send" to send it (second automation:
// "When a record matches conditions: Send is checked" -> "Send email" using the Draft email field).
//
// Fields this script expects (rename here if your base uses other names):
const CONFIG = {
    reportsTable: 'Partner reports',
    zipTable: 'People by ZIP',          // optional; leave '' if you don't keep ZIP rows in this base
    zipLinkField: 'report_id',          // field in the ZIP table that holds the report ID
    fields: {
        reportId: 'report_id', partnerId: 'partner_id', households: 'total_households', people: 'total_individuals',
        ages: ['age_0_17', 'age_18_64', 'age_65_plus'],
        needsReview: 'Needs review',    // checkbox
        notes: 'Check notes',           // long text
        draft: 'Draft email',           // long text
    },
    peoplePerHousehold: { min: 1.2, max: 8 },
    tolerance: 0.02,                    // totals may be off by 2% (and always by 2 people)
    onePersonSites: [],                   // partner IDs where 1 person per household is normal (senior housing, shelters)
};

// ---- the five rules: plain arithmetic, the same as the staff checker ----
function checkReport(r, zipPeople, cfg) {
    const out = [];
    const n = v => (v === null || v === undefined || v === '' ? null : Number(v));
    const hh = n(r.households), ppl = n(r.people), ages = r.ages.map(n);
    const off = (a, b) => Math.abs(a - b) > Math.max(2, cfg.tolerance * b);
    const fmt = v => Math.round(v).toLocaleString('en-US');
    const all = [hh, ppl, ...ages].filter(v => v !== null);
    if (all.some(v => v < 0 || v !== Math.round(v))) out.push('A count is negative or not a whole number.');
    if (hh === null || ppl === null) { out.push('Households or people was left blank.'); return out; }
    if (hh === 0 || ppl === 0) { out.push(`${fmt(hh)} households and ${fmt(ppl)} people: one of them was left at 0.`); return out; }
    const asum = ages.every(a => a !== null) ? ages.reduce((a, b) => a + b, 0) : null;
    if (hh > ppl) out.push(`${fmt(hh)} households but only ${fmt(ppl)} people. A household has at least one person.` + (asum !== null ? ` The age groups add up to ${fmt(asum)}.` : ''));
    else {
        const ratio = ppl / hh;
        if (ratio > cfg.peoplePerHousehold.max) {
            const d = [10, 100, 1000].find(d => ppl / d / hh >= cfg.peoplePerHousehold.min && ppl / d / hh <= 5);
            out.push(`${fmt(ppl)} people across ${fmt(hh)} households is about ${fmt(ratio)} per household.` + (d ? ` Did you mean ${fmt(ppl / d)}?` : ''));
        } else if (hh >= 20 && ratio < cfg.peoplePerHousehold.min && !cfg.onePersonSites.includes(r.partnerId)) {
            out.push(`${fmt(ppl)} people across ${fmt(hh)} households is ${ratio.toFixed(2)} per household. Was the household number typed in both boxes?`);
        }
    }
    if (asum !== null && off(asum, ppl) && !(ppl / hh > cfg.peoplePerHousehold.max)) out.push(`The age groups add up to ${fmt(asum)}, but people served is ${fmt(ppl)}.`);
    if (zipPeople !== null && off(zipPeople, ppl) && !(ppl / hh > cfg.peoplePerHousehold.max)) out.push(`People by ZIP add up to ${fmt(zipPeople)}, but people served is ${fmt(ppl)}.`);
    return out;
}

function draftEmail(r, issues) {
    return `Hi! Thank you for sending your monthly report (${r.reportId}). We received ${Number(r.households).toLocaleString('en-US')} households and ` +
        `${Number(r.people).toLocaleString('en-US')} people. A number needs a second look:\n\n` + issues.map(i => '- ' + i).join('\n') +
        `\n\nCould you reply with the right number? There's no need to fill in the form again. Thank you for all you do!`;
}

// ---- Airtable glue (skipped when this file is loaded by the test) ----
if (typeof base !== 'undefined' && typeof input !== 'undefined') {
    const { recordId } = input.config();
    const F = CONFIG.fields;
    const table = base.getTable(CONFIG.reportsTable);
    const rec = await table.selectRecordAsync(recordId);
    const get = f => { const v = rec.getCellValue(f); return v && typeof v === 'object' && 'name' in v ? v.name : v; };
    const r = { reportId: get(F.reportId), partnerId: get(F.partnerId), households: get(F.households), people: get(F.people), ages: F.ages.map(get) };
    let zipPeople = null;
    if (CONFIG.zipTable) {
        const zq = await base.getTable(CONFIG.zipTable).selectRecordsAsync({ fields: [CONFIG.zipLinkField, 'people'] });
        const mine = zq.records.filter(z => String(z.getCellValueAsString(CONFIG.zipLinkField)) === String(r.reportId));
        if (mine.length) zipPeople = mine.reduce((a, z) => a + (Number(z.getCellValue('people')) || 0), 0);
    }
    const issues = checkReport(r, zipPeople, CONFIG);
    await table.updateRecordAsync(recordId, {
        [F.needsReview]: issues.length > 0,
        [F.notes]: issues.length ? issues.join('\n') : 'Checked: no problems found.',
        [F.draft]: issues.length ? draftEmail(r, issues) : '',
    });
    output.set('needs_review', issues.length > 0);
}

