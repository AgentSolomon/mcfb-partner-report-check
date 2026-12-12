"""Rebuild the 4B check pack embedded in artifact.html from kits/check_match.

Run after changing a 4B rule:  python tools/build_check_pack.py
The pack holds scan IDs, donor IDs, amounts and reasons only. No donor names.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kits.check_match import match as M  # noqa: E402


def build() -> dict:
    s, d, k = M.load()
    m = M.match(s, d)
    ready = (m["confidence"] == "High") & (m["needs_a_person"] == "")
    q = m[~ready]
    sc = M.score(m, k)
    return {
        "n": len(m), "auto": int(ready.sum()), "total": round(float(m["amount"].sum()), 2),
        "queue": [[r.scan_id, float(r.amount), r.constituent_id, r.confidence, r.needs_a_person, r.candidates] for r in q.itertuples()],
        "follow": int((m["follow_up"] != "").sum()),
        "batches": [[r.deposit_batch, int(r.checks), round(float(r.total), 2), int(r.ready_to_import), round(float(r.ready_dollars), 2),
                     round(float(r.for_a_person_dollars), 2)] for r in M.batch_totals(m).itertuples()],
        "score": {x: y for x, y in sc.items() if x != "wrong"} if sc else None,
    }


if __name__ == "__main__":
    p = ROOT / "artifact.html"
    html = p.read_text()
    pack = json.dumps(build(), separators=(",", ":")).replace("</", "<\\/")
    new, n = re.subn(r'(<script id="cpack" type="application/json">).*?(</script>)', lambda mm: mm.group(1) + pack + mm.group(2), html, flags=re.S)
    assert n == 1, "cpack block not found"
    p.write_text(new)
    print("artifact.html check pack rebuilt")
