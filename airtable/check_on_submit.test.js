// node airtable/check_on_submit.test.js : runs the Airtable script's rules on the pack's sample reports.
const fs = require('fs'), path = require('path'), assert = require('assert');
// Load the rules part of the script (everything before the Airtable glue) without Airtable's globals.
const src = fs.readFileSync(path.join(__dirname, 'check_on_submit.js'), 'utf8').split('// ---- Airtable glue')[0];
const { checkReport, draftEmail, CONFIG } = new Function(src + '\nreturn { checkReport, draftEmail, CONFIG };')();
const csv = f => { const [h, ...rows] = fs.readFileSync(path.join(__dirname, '..', 'data', f), 'utf8').trim().split(/\r?\n/);
  const H = h.split(','); return rows.map(r => { const c = r.split(','); return Object.fromEntries(H.map((k, i) => [k, c[i]])); }); };
const reports = csv('p4a_partner_reports_nov.csv'), zips = csv('p4a_partner_reports_nov_by_zip.csv');
const partners = csv('shared_partners.csv');
const cfg = { ...CONFIG, onePersonSites: partners.filter(p => /Senior housing|Shelter/.test(p.type)).map(p => p.partner_id) };
const zsum = {}; for (const z of zips) zsum[z.report_id] = (zsum[z.report_id] || 0) + Number(z.people);
const flagged = {};
for (const r of reports) {
  const iss = checkReport({ reportId: r.report_id, partnerId: r.partner_id, households: r.total_households, people: r.total_individuals,
    ages: CONFIG.fields.ages.map(a => r[a]) }, zsum[r.report_id] ?? null, cfg);
  if (iss.length) flagged[r.report_id] = iss;
}
// The planted arithmetic mistakes these five rules are meant to catch:
for (const rid of ['R30113', 'R30160', 'R30129', 'R30162', 'R30145', 'R30181', 'R30148', 'R30186']) assert(flagged[rid], `missed ${rid}`);
// and nothing else in the sample:
assert.deepStrictEqual(Object.keys(flagged).sort(), ['R30113', 'R30129', 'R30145', 'R30148', 'R30160', 'R30162', 'R30181', 'R30186']);
console.log(`ok: ${Object.keys(flagged).length} reports flagged, all planted, no false flags`);
console.log(flagged.R30113.join(' | '));
assert(draftEmail({ reportId: 'R1', households: 610, people: 189400 }, ['x']).includes('610 households'));
