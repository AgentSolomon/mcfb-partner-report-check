"""Problem 4B: match mailed checks to donor IDs, entirely on this computer.

Donor names never leave the machine: matching is plain Python string work,
and nothing on this tab calls Claude. What staff get is a list by donor ID with
a confidence level and a reason, a short queue for a person, and a gift file
shaped for a Raiser's Edge import that a person reviews and imports.
"""
from __future__ import annotations

import difflib
import re
from pathlib import Path

import pandas as pd

from common.config import data_path, load_config

DROP = {"FAMILY", "TRUST", "LLC", "INC", "THE", "MR", "MRS", "MS", "DR", "FOUNDATION", "AND", "JR", "SR", "REVOCABLE", "LIVING"}


def cfg() -> dict:
    return load_config().get("check_match", {})


def _people(name: str) -> list[tuple[str, str]]:
    """'BLAKE BRAZOSBY & FINLEY BRAZOSBY' -> [('BLAKE','BRAZOSBY'), ('FINLEY','BRAZOSBY')]. Initials kept as 1 letter."""
    out = []
    for part in re.split(r"\s*&\s*|\s+AND\s+", str(name).upper()):
        toks = [t.strip(".,") for t in part.split() if t.strip(".,")]
        toks = [t for t in toks if t not in DROP]
        if not toks:
            continue
        last = toks[-1]
        firsts = [t for t in toks[:-1] if len(t) > 1] or [t for t in toks[:-1]]
        out.append((firsts[0] if firsts else "", last))
    # 'SKYLER & DREW ROADRUNNER': give the surname to people who have none
    if len(out) > 1 and out[0][0] == "" and out[-1][1]:
        out = [(f or l, out[-1][1]) if f == "" else (f, l) for f, l in out]
    return out


def load(folder: str | Path | None = None):
    folder = Path(folder) if folder else data_path(load_config()["partner_reports"]["data_dir"])
    scans = pd.read_csv(folder / "p4b_check_scans.csv", dtype=str, keep_default_na=False)
    donors = pd.read_csv(folder / "p2_constituents.csv", dtype=str, keep_default_na=False)
    keyf = folder / "answer-keys" / "p4b_ANSWER_KEY_check_matches.csv"
    key = pd.read_csv(keyf, dtype=str, keep_default_na=False) if keyf.exists() else None
    return scans, donors, key


def _money(v):
    try:
        return float(str(v).replace("$", "").replace(",", ""))
    except ValueError:
        return None


def match(scans: pd.DataFrame, donors: pd.DataFrame) -> pd.DataFrame:
    ids = set(donors["constituent_id"])
    d = donors.set_index("constituent_id")
    index: dict[str, list[tuple[str, str]]] = {}  # surname -> [(id, first)]
    for r in donors.itertuples():
        for f, l in _people(r.display_name):
            index.setdefault(l, []).append((r.constituent_id, f))
    surnames = list(index)
    cm = cfg()
    sim = float(cm.get("name_similarity", 0.85))
    high, medium = int(cm.get("high_score", 6)), int(cm.get("medium_score", 4))
    max_cands = int(cm.get("max_candidates", 3))
    dup_key = scans["check_number"].astype(str) + "|" + scans["payer_name_printed"].str.upper() + "|" + scans["amount_numeric"].astype(str)
    dups = set(dup_key[dup_key.duplicated(keep="first")].index)
    rows = []
    for i, s in zip(scans.index, scans.itertuples()):
        reasons, needs, cid, conf = [], [], "", ""
        amt_num, amt_word = _money(s.amount_numeric), _money(s.amount_written)
        amount = amt_word if amt_word is not None else amt_num
        if amt_num is not None and amt_word is not None and abs(amt_num - amt_word) > 0.005:
            needs.append(f"Amounts disagree: {amt_num:,.2f} in numbers, {amt_word:,.2f} in words. Recording the written amount; confirm.")
        bc = re.match(r"\*?(C\d+)\|([^*]+)\*?", s.reply_slip_barcode or "")
        slip_id = (bc.group(1) if bc else "") or s.reply_slip_id_printed
        appeal = (bc.group(2) if bc else "") or s.reply_slip_appeal_code or cm.get("no_slip_appeal", "UNSOL")
        candidates = ""
        people = _people(s.payer_name_printed)

        def name_score(c):
            best = 0
            for f, l in _people(d.at[c, "display_name"]):
                for pf, pl in people:
                    sc = difflib.SequenceMatcher(None, pl, l).ratio()
                    if sc < sim:
                        continue
                    sc = 2 + (2 if pf and pf == f else 1 if pf and f and pf[0] == f[0] else 0)
                    best = max(best, sc)
            return best

        if slip_id and slip_id in ids:
            cid = slip_id
            ns = name_score(cid)
            how = "barcode" if bc else "donor ID printed on the reply slip"
            if ns >= 2 or not people:
                conf = "High"
                reasons.append(f"Matched by {how}; the name on the check agrees.")
            else:
                conf = "Medium"
                reasons.append(f"Matched by {how}, but the name on the check is different (a trust, business or spouse?).")
                needs.append("Slip and check names differ: confirm the slip's donor is right.")
        else:
            if slip_id:
                needs.append(f"Slip ID {slip_id} isn't in the donor file.")
            cands: dict[str, int] = {}
            for pf, pl in people:
                for sn in difflib.get_close_matches(pl, surnames, n=3, cutoff=sim):
                    for c, f in index[sn]:
                        sc = 2 + (2 if pf and pf == f else 1 if pf and f and pf[0] == f[0] else 0)
                        sc += 2 if d.at[c, "zip"] == s.payer_zip else 0
                        cands[c] = max(cands.get(c, 0), sc)
            named = {k: v for k, v in cands.items() if v % 2 == 1 or v - (2 if d.at[k, "zip"] == s.payer_zip else 0) >= 3}
            no_first = bool(people) and all(pf == "" for pf, _ in people)
            if cands and no_first:
                # A trust or business check has no first name to compare, so a missing first name is not a mismatch.
                in_zip = [k for k in cands if d.at[k, "zip"] == s.payer_zip]
                pool = in_zip or list(cands)
                candidates = ", ".join(pool[:max_cands])
                if len(in_zip) == 1:
                    cid, conf = in_zip[0], "Medium"
                    reasons.append("Check from a trust or business with no first name; one donor with that surname lives in this ZIP.")
                    needs.append("Confirm the trust or business belongs to this donor, then link it in Raiser's Edge.")
                elif len(pool) <= max_cands:
                    cid, conf = pool[0], "Low"
                    reasons.append(f"Check from a trust or business with no first name; {len(pool)} donors share the surname.")
                    needs.append("Pick the right donor from the candidates, or create a record for the trust.")
                else:
                    cid, conf, candidates = "NEW", "Trust?", ""
                    reasons.append(f"Check from a trust or business with no first name; {len(pool)} donors share the surname, too many to guess.")
                    needs.append("Look the trust up in Raiser's Edge (the donor may have it linked), or ask Donor Relations.")
                cands = {}
            elif cands and not named:
                same = sorted(cands, key=lambda k: -cands[k])[:max_cands]
                cid, conf, candidates = "NEW", "New donor?", ", ".join(same)
                reasons.append("Surname is on file but no first name or initial matches (" + ", ".join(same) + "), so likely a new donor.")
                needs.append("Check Raiser's Edge for a relative or name change before creating a new record.")
                cands = {}
            ranked = sorted(cands.items(), key=lambda x: -x[1])
            top = [k for k, v in ranked if v == ranked[0][1]] if ranked else []
            if ranked and not candidates:
                candidates = ", ".join(k for k, _ in ranked[:max_cands])
            if ranked and ranked[0][1] >= high and len(top) == 1:
                cid, conf = top[0], "High"
                reasons.append("Matched by full name and ZIP; only one donor fits.")
            elif ranked and ranked[0][1] >= medium and len(top) == 1:
                cid, conf = top[0], "Medium"
                reasons.append("Name matches but not fully (initial only, or a different ZIP).")
                needs.append("Confirm the donor: partial name match.")
            elif top:
                cid, conf = top[0], "Low"
                reasons.append(f"{len(top)} donors fit equally well: " + ", ".join(top[:4]) + ".")
                needs.append("Pick the right donor from the candidates.")
            elif not cid:
                cid, conf = "NEW", "New donor?"
                reasons.append("No donor in the file matches this name.")
                needs.append("Check Raiser's Edge, then create a new record if needed.")
        if conf == "High":
            candidates = ""  # one donor fits; other IDs would only distract the reviewer
        if i in dups:
            needs.append("Same check number, payer and amount as an earlier scan: possible double scan. Check the deposit before importing.")
        notes = " ".join([s.memo_line, s.reply_slip_handwritten]).lower()
        fund = "General operating"
        actions = []
        if "backpack" in notes:
            fund = "Backpack program"
            actions.append("Restricted to the Backpack program")
        if "no more mail" in notes:
            actions.append("Donor asks for email instead of mail")
        if "monthly" in notes:
            actions.append("Asked about monthly giving: Donor Relations follow-up")
        if "address" in notes:
            needs.append("New address on the back: update it in Raiser's Edge by hand.")
        if "in memory" in notes:
            actions.append("Tribute gift: check for an honoree card")
        if cid in ids and d.at[cid, "do_not_solicit"] == "yes":
            actions.append("Do not solicit: thank only")
        rows.append({"scan_id": s.scan_id, "deposit_batch": s.deposit_batch, "check_number": s.check_number, "check_date": s.check_date,
                     "constituent_id": cid, "confidence": conf, "candidates": candidates, "amount": amount, "appeal_code": appeal, "fund": fund,
                     "why": " ".join(reasons), "needs_a_person": " ".join(needs), "follow_up": "; ".join(actions)})
    return pd.DataFrame(rows)


def gift_import(m: pd.DataFrame) -> pd.DataFrame:
    """Rows staff review, then import into Raiser's Edge. IDs only, no names."""
    g = m[m["constituent_id"] != "NEW"].copy()
    return pd.DataFrame({"Constituent ID": g["constituent_id"], "Gift date": g["check_date"], "Gift amount": g["amount"].map(lambda v: f"{v:.2f}"),
                         "Payment method": "Check", "Check number": g["check_number"], "Appeal": g["appeal_code"], "Fund": g["fund"],
                         "Batch": g["deposit_batch"], "Confidence": g["confidence"]})


def batch_totals(m: pd.DataFrame) -> pd.DataFrame:
    """Per deposit batch: count and dollars, split by ready vs. for a person, to tie out against the bank deposit slip."""
    ready = (m["confidence"] == "High") & (m["needs_a_person"] == "")
    t = m.assign(ready_amt=m["amount"].where(ready, 0.0), queue_amt=m["amount"].where(~ready, 0.0), ready=ready)
    out = t.groupby("deposit_batch").agg(checks=("scan_id", "count"), total=("amount", "sum"), ready_to_import=("ready", "sum"),
                                         ready_dollars=("ready_amt", "sum"), for_a_person_dollars=("queue_amt", "sum")).reset_index()
    out["ready_to_import"] = out["ready_to_import"].astype(int)
    return out


def score(m: pd.DataFrame, key: pd.DataFrame | None) -> dict | None:
    if key is None:
        return None
    j = m.merge(key, on="scan_id", how="inner")
    j["donor_ok"] = j["constituent_id"] == j["true_constituent_id"]
    j["appeal_ok"] = j["appeal_code_x"] == j["appeal_code_y"]
    j["amount_ok"] = (j["amount"] - j["amount_to_record"].astype(float)).abs() < 0.005
    auto = j[(j["confidence"] == "High") & (j["needs_a_person"] == "")]
    return {"n": len(j), "donor": int(j["donor_ok"].sum()), "appeal": int(j["appeal_ok"].sum()), "amount": int(j["amount_ok"].sum()),
            "auto": len(auto), "auto_right": int(auto["donor_ok"].sum()), "queue": len(j) - len(auto),
            "wrong": j[~j["donor_ok"]][["scan_id", "constituent_id", "confidence", "true_constituent_id", "why_tricky"]]}
