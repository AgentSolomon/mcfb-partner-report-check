"""Problem 4A: check monthly partner reports before the numbers go anywhere.

Every check is plain pandas, so the same files always give the same flags.
Each flag carries what we saw, why it matters and what a person should do.
Claude never decides a flag; it only writes the summary and reminder drafts
from the flag list (IDs and totals only, never anything about a person).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from common import claude, importer
from common.config import data_path, load_config
from .schema import FILES, SCHEMAS

FIX = "Fix before sending"
CHECK = "Check"
NOTE = "Note"
SEV_ORDER = {FIX: 0, CHECK: 1, NOTE: 2}
AGES = ["age_0_17", "age_18_64", "age_65_plus"]
ETH = ["eth_black", "eth_hispanic", "eth_white", "eth_asian", "eth_other"]


def cfg() -> dict:
    return load_config()["partner_reports"]


# ------------------------------------------------------------------ loading
@dataclass
class Pack:
    reports: pd.DataFrame
    by_zip: pd.DataFrame
    expected: pd.DataFrame
    partners: pd.DataFrame
    zips: pd.DataFrame
    visits: pd.DataFrame | None = None
    answer_key: pd.DataFrame | None = None
    standin: bool = False
    import_notes: list | None = None


def load_pack(folder: str | Path | None = None, overrides: dict | None = None, use_claude: bool = False) -> Pack:
    """Read every pack file through the column-mapping importer.

    overrides: {table: path-or-uploaded-file} to replace single files.
    """
    folder = Path(folder) if folder else data_path(cfg()["data_dir"])
    overrides = overrides or {}
    out, notes = {}, []
    for table, fname in FILES.items():
        src = overrides.get(table) or (folder / fname)
        if not hasattr(src, "read") and not Path(src).exists():
            out[table] = None
            continue
        raw = importer.read_table(src, getattr(src, "name", str(src)))
        mapping = importer.propose_mapping(raw, SCHEMAS[table], "partner_reports", table, use_claude)
        df, issues = importer.apply_mapping(raw, SCHEMAS[table], mapping)
        notes += [f"{fname}: {i}" for i in issues]
        out[table] = df
    for t in ("reports", "by_zip", "expected", "partners", "zips"):
        if out.get(t) is None:
            raise FileNotFoundError(f"Missing {FILES[t]} in {folder}")
    return Pack(**out, standin=(folder / "STANDIN.txt").exists() and not overrides, import_notes=notes)


# ------------------------------------------------------------------- checks
def _flag(rows, r, check, sev, saw, why, todo):
    rows.append({"report_id": "" if r is None else str(r.report_id), "partner_id": str(r.partner_id) if r is not None else "",
                 "severity": sev, "check": check, "what_we_saw": saw, "why_it_matters": why, "what_to_do": todo})


def _n(v):
    return None if v is None or pd.isna(v) else float(v)


def _fmt(v):
    return "blank" if v is None or pd.isna(v) else f"{v:,.0f}"


def run_checks(p: Pack, month: str | None = None) -> pd.DataFrame:
    c = cfg()
    rep = p.reports.copy()
    month = month or rep["reporting_month"].mode().iat[0]
    y, m = map(int, month.split("-"))
    nxt = pd.Timestamp(year=y, month=m, day=1) + pd.DateOffset(months=1)
    partner_due = nxt + pd.Timedelta(days=c["partner_due_day"] - 1)
    lead_due = nxt + pd.Timedelta(days=c["leadership_due_day"] - 1)
    service = set(p.zips["zip"].astype(str).str.zfill(5))
    known = set(p.partners["partner_id"].astype(str))
    ptype = p.partners.set_index("partner_id")["type"].astype(str).to_dict()
    singles = set(c.get("one_person_household_types", []))
    fam = p.partners.set_index("partner_id")["families_per_week"].to_dict() if "families_per_week" in p.partners else {}
    zsum = p.by_zip.groupby("report_id")["people"].sum().to_dict()
    zrows = p.by_zip.groupby("report_id")
    lo, hi = c["people_per_household"]["min"], c["people_per_household"]["max"]
    tol = c["sum_tolerance"]
    rows: list[dict] = []

    # duplicates: same report id twice, or same partner with identical numbers
    numeric = ["total_households", "total_individuals", *AGES, *ETH]
    dup_id = rep[rep.duplicated("report_id", keep="first")]
    dup_val = rep[rep.duplicated(numeric, keep="first") & ~rep.index.isin(dup_id.index)]
    sig = lambda r: "|".join(str(getattr(r, c)) for c in numeric)  # noqa: E731
    first = {}
    for r in rep.itertuples():
        first.setdefault(sig(r), r.report_id)
    for r in pd.concat([dup_id, dup_val]).itertuples():
        twin = first.get(sig(r), "another report")
        _flag(rows, r, "Duplicate submission", FIX, f"Same numbers as {twin}",
              "It would count the same people twice in every total.", "Keep one copy and delete the other in Airtable.")
    rep = rep.drop(pd.concat([dup_id, dup_val]).index)

    for r in rep.itertuples():
        hh, ind = _n(r.total_households), _n(r.total_individuals)
        if r.partner_id not in known:
            _flag(rows, r, "Unknown partner", CHECK, f"{r.partner_id} isn't on the partner list",
                  "Totals by partner and by type won't add up.", "Check the partner ID on the form.")
        if str(r.reporting_month) != month:
            _flag(rows, r, "Wrong month", FIX, f"Says {r.reporting_month} but came in with the {month} reports",
                  "It would land in the wrong month's totals.", f"Confirm with the partner which month it covers; fix to {month} if it's this month.")
        if pd.notna(r.submitted_on) and r.submitted_on > lead_due:
            _flag(rows, r, "Submitted late", CHECK, f"Entered {r.submitted_on:%b %d}, after the leadership deadline ({lead_due:%b %d})",
                  "Leadership totals sent on time won't include it.", "Add it to the totals and note the late report.")
        elif pd.notna(r.submitted_on) and r.submitted_on > partner_due:
            _flag(rows, r, "Submitted after the due date", NOTE, f"Entered {r.submitted_on:%b %d}, due {partner_due:%b %d}",
                  "Not a data problem; worth a reminder next month.", "No change needed.")
        if hh is None or ind is None:
            missing = " and ".join(n for n, v in (("households", hh), ("individuals", ind)) if v is None)
            _flag(rows, r, "Missing count", FIX, f"{missing.capitalize()} left blank",
                  "Every total that uses it will be short.", "Ask the partner for the number.")
            continue
        if hh > ind:
            _flag(rows, r, "Households and individuals swapped", FIX, f"{_fmt(hh)} households but only {_fmt(ind)} people",
                  "A household has at least one person, so these are almost certainly reversed.",
                  f"Likely households = {_fmt(ind)}, individuals = {_fmt(hh)}. Confirm and swap.")
            continue
        ratio = ind / hh if hh else 0
        ages = [_n(getattr(r, a)) for a in AGES]
        skip_sums = False
        if ratio > hi:
            fix = ""
            for d in (10, 100, 1000):
                if lo <= (ind / d) / hh <= 5:
                    fix = f" Dropping {'one zero' if d == 10 else str(len(str(d)) - 1) + ' zeros'} gives {_fmt(ind / d)}, about {ind / d / hh:.1f} per household."
                    if all(a is not None for a in ages) and abs(sum(ages) - ind / d) <= max(2, tol * ind / d):
                        fix += f" The age bands add up to {_fmt(sum(ages))}, which backs this up."
                        skip_sums = True
                    break
            _flag(rows, r, "Extra zeros" if fix else "Too many people per household", FIX,
                  f"{_fmt(ind)} people across {_fmt(hh)} households ({ratio:,.0f} per household)",
                  "No household is that large; one number is mistyped.", ("Confirm with the partner." + fix).strip())
        elif hh >= 20 and ratio < lo and ptype.get(r.partner_id) not in singles:
            _flag(rows, r, "People count looks like households", CHECK,
                  f"{_fmt(ind)} people across {_fmt(hh)} households ({ratio:.2f} per household)",
                  "Real households average 2 to 3 people, so the household count may have been typed in both boxes.",
                  "Ask the partner for the number of people.")
        usual = fam.get(r.partner_id)
        if usual and usual == usual and ratio <= hi:
            usual_hh = usual * c["weeks_per_month"]
            if hh > c["oversize_vs_usual"] * usual_hh:
                _flag(rows, r, "Far above usual size", CHECK, f"{_fmt(hh)} households vs about {_fmt(usual_hh)} usual a month",
                      "Could be a big event, or a typo.", "Check with the partner before it goes in the totals.")
        if skip_sums:
            continue
        if all(a is not None for a in ages) and abs(sum(ages) - ind) > max(2, tol * ind):
            _flag(rows, r, "Age bands don't add up", CHECK, f"Ages add to {_fmt(sum(ages))}; people served is {_fmt(ind)}",
                  "Houston Food Bank's survey needs ages that match the total.", "Ask which number is right.")
        eth = [_n(getattr(r, e)) for e in ETH]
        if all(e is not None for e in eth) and abs(sum(eth) - ind) > max(2, tol * ind):
            _flag(rows, r, "Ethnicity doesn't add up", CHECK, f"Ethnicity counts add to {_fmt(sum(eth))}; people served is {_fmt(ind)}",
                  "Houston Food Bank's survey needs these to match the total.", "Ask the partner to recheck the breakdown.")
        v = _n(r.veterans)
        if v is not None and v > ind:
            _flag(rows, r, "More veterans than people", FIX, f"{_fmt(v)} veterans, {_fmt(ind)} people",
                  "Impossible as entered.", "Ask the partner for the veteran count.")
        pct = _n(r.pct_food_from_mcfb)
        if pct is not None and not 0 <= pct <= 100:
            _flag(rows, r, "Share of food out of range", CHECK, f"Share of food from MCFB = {pct:,.0f}%",
                  "A share has to be between 0 and 100.", "Ask the partner for the right percentage.")
        is_l2f = "link2feed" in str(r.source).lower()
        if r.report_id in zsum:
            zt = zsum[r.report_id]
            if abs(zt - ind) > max(2, tol * ind):
                _flag(rows, r, "ZIP total doesn't match", CHECK, f"People by ZIP add to {_fmt(zt)}; people served is {_fmt(ind)}",
                      "The ZIP file to Houston Food Bank would disagree with the totals.", "Ask the partner to recheck the ZIP counts.")
            bad = [str(z) for z in zrows.get_group(r.report_id)["zip"] if str(z).zfill(5) not in service]
            if bad:
                _flag(rows, r, "ZIP outside service area", CHECK, f"ZIP {', '.join(sorted(set(bad)))} isn't one of MCFB's ZIP codes",
                      "Out-of-area people may be real, but a typo is more likely.", "Confirm the ZIP with the partner.")
        elif not is_l2f:
            _flag(rows, r, "No ZIP breakdown", CHECK, "Form report with no people-by-ZIP rows",
                  "The ZIP file to Houston Food Bank will be short.", "Ask the partner for people by ZIP.")

    # who hasn't reported
    got = rep[rep["reporting_month"].astype(str) == month].groupby("partner_id").size().to_dict()
    for e in p.expected.itertuples():
        due = int((_n(e.reports_due) or 0))
        have = got.get(e.partner_id, 0)
        if due > have:
            l2f = bool(e.on_link2feed)
            _flag(rows, None, "No report yet", FIX if not l2f else CHECK, f"{e.partner_id}: {have} of {due} {e.report_kind.lower()} report(s) in",
                  "Its people won't be in any total.",
                  "Pull its numbers from Link2Feed." if l2f else "Send the partner a reminder (draft on the Reminders tab).")
            rows[-1]["partner_id"] = str(e.partner_id)

    out = pd.DataFrame(rows, columns=["report_id", "partner_id", "severity", "check", "what_we_saw", "why_it_matters", "what_to_do"])
    out["_s"] = out["severity"].map(SEV_ORDER)
    return out.sort_values(["_s", "check", "partner_id"]).drop(columns="_s").reset_index(drop=True)


# ------------------------------------------------------------------ scoring
def score(flags: pd.DataFrame, key: pd.DataFrame | None) -> dict | None:
    """Compare flags with the pack's answer key: did we catch each planted issue?"""
    if key is None or not len(key):
        return None
    timing = {"Submitted late", "Submitted after the due date"}
    flags = flags[(flags["severity"] != NOTE) & ~flags["check"].isin(timing)]
    fr = set(flags["report_id"].astype(str)) - {""}
    fp = set(flags.loc[flags["report_id"] == "", "partner_id"].astype(str))
    rows = []
    for k in key.itertuples():
        rid = "" if pd.isna(k.report_id) else str(k.report_id)
        hit = (rid in fr) if rid else (str(k.partner_id) in fp or str(k.partner_id) in set(flags["partner_id"]))
        how = flags[(flags["report_id"] == rid) if rid else (flags["partner_id"] == str(k.partner_id))]["check"].unique()
        rows.append({"report_id": rid, "partner_id": k.partner_id, "planted_issue": k.issue, "caught": hit,
                     "our_flag": "; ".join(how)})
    t = pd.DataFrame(rows)
    keyed = set(t["report_id"]) - {""}
    serious = flags
    extra = serious[(serious["report_id"] != "") & ~serious["report_id"].isin(keyed)]
    return {"table": t, "caught": int(t["caught"].sum()), "total": len(t), "extra": extra}


# ------------------------------------------------------------------- totals
def totals(p: Pack, flags: pd.DataFrame, month: str | None = None) -> dict:
    """Totals two ways: everything as entered, and only reports with nothing to fix."""
    dups = set(flags.loc[flags["check"] == "Duplicate submission", "report_id"])
    rep = p.reports.drop_duplicates("report_id")
    rep = rep[~rep["report_id"].isin(dups)]
    month = month or rep["reporting_month"].mode().iat[0]
    rep = rep[rep["reporting_month"].astype(str) == month]
    held = set(flags.loc[(flags["severity"] == FIX) & (flags["check"] != "Duplicate submission"), "report_id"]) - {""}
    clean = rep[~rep["report_id"].isin(held)]
    cols = ["total_households", "total_individuals", *AGES, "veterans"]
    t = pd.DataFrame({"as_entered": rep[cols].sum(), "ready_to_send": clean[cols].sum()})
    t.index = ["Households (visits)", "People (visits)", "Ages 0-17", "Ages 18-64", "Ages 65+", "Veterans"]
    return {"table": t, "reports": len(rep), "ready": len(clean), "held": sorted(held)}


def zip_file(p: Pack, flags: pd.DataFrame) -> pd.DataFrame:
    """People by ZIP from form reports that passed, ready for Houston's ZIP file."""
    held = set(flags.loc[flags["severity"] == FIX, "report_id"]) - {""}
    z = p.by_zip[~p.by_zip["report_id"].isin(held)].copy()
    z["zip"] = z["zip"].astype(str).str.zfill(5)
    t = z.groupby("zip")["people"].sum().reset_index().sort_values("people", ascending=False)
    names = p.zips.assign(zip=p.zips["zip"].astype(str).str.zfill(5)).set_index("zip")["town"].to_dict()
    t.insert(1, "town", t["zip"].map(names).fillna("outside service area"))
    return t


# ------------------------------------------------------------ Claude words
def summary(flags: pd.DataFrame, tot: dict, sc: dict | None, month: str) -> str:
    counts = flags.groupby(["severity", "check"]).size().reset_index(name="n")
    facts = counts.to_csv(index=False)
    t = tot["table"]
    prompt = (f"Month: {month}. Reports in: {tot['reports']}. Ready to send: {tot['ready']}. Held for a fix: {len(tot['held'])}.\n"
              f"People (visits) as entered: {t.at['People (visits)', 'as_entered']:,.0f}; ready to send: {t.at['People (visits)', 'ready_to_send']:,.0f}.\n"
              f"Flags by severity and check (CSV):\n{facts}\n"
              "Write a 4-6 sentence note for the Programs Manager: what's ready, what's held and why, "
              "the single biggest number problem, and what to do first. Plain text, no headings.")
    txt = claude.ask_text(claude.org_system_prompt("You help Programs staff check monthly partner reports."), prompt, 600)
    if txt:
        return txt.strip()
    fix = (flags["severity"] == FIX).sum()
    top = flags["check"].value_counts().head(3)
    return (f"{tot['ready']} of {tot['reports']} {month} reports are ready to send. {len(tot['held'])} are held until "
            f"someone fixes them, and there are {fix} fix-before-sending flags in all. Most common: "
            + ", ".join(f"{k.lower()} ({v})" for k, v in top.items())
            + f". People served as entered is {t.at['People (visits)', 'as_entered']:,.0f}; with held reports set aside it is "
            f"{t.at['People (visits)', 'ready_to_send']:,.0f}. Start with the missing reports and the extra-zero typos.")


def reminder(partner_id: str, label: str, items: pd.DataFrame, month: str) -> str:
    """A short text or email draft to a partner. Staff review and send it themselves."""
    lines = "\n".join(f"- {r.check}: {r.what_we_saw}" for r in items.itertuples())
    txt = claude.ask_text(
        claude.org_system_prompt("You draft short, friendly messages from Programs staff to partner pantries, many run by volunteers."),
        f"Partner: {label or partner_id}. Month: {month}. Issues found in their monthly report:\n{lines}\n"
        "Write a text-message-length note (under 70 words) thanking them and asking for the specific fix. "
        "No greeting name placeholders, no sign-off name.", 300)
    if txt:
        return txt.strip()
    if (items["check"] == "No report yet").all():
        return (f"Hi {label or partner_id}! Thank you for all you do. We haven't received your {month} monthly report yet. "
                "Could you send it this week? Reply here if anything's getting in the way.")
    return (f"Hi {label or partner_id}! Thank you for sending your {month} report. A couple of numbers need a second look:\n{lines}\n"
            "Could you confirm the right numbers? Thank you!")
