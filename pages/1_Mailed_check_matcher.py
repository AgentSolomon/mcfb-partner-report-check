"""Problem 4B bonus: match mailed checks to donor IDs, on this computer only."""
import io

import pandas as pd
import streamlit as st

from kits.check_match import match as M

st.set_page_config(page_title="Mailed check matcher", page_icon="✉️", layout="wide")
st.title("✉️ Mailed check matcher")
st.caption("Montgomery County Food Bank · match each scanned check to a donor ID before it's typed into Raiser's Edge")
st.markdown(":orange-background[**Made-up sample data**] · **runs only on this computer: donor names never go to Claude or the cloud** · "
            "a person reviews the queue and does the import")

scans, donors, key = M.load()
up = st.sidebar.file_uploader("Scanned check fields (CSV)", type=["csv"])
if up is not None:
    scans = pd.read_csv(up, dtype=str, keep_default_na=False)
m = M.match(scans, donors)
auto = m[(m["confidence"] == "High") & (m["needs_a_person"] == "")]
queue = m.drop(auto.index)
sc = M.score(m, key)

c = st.columns(4)
c[0].metric("Checks", len(m))
c[1].metric("Ready to import", len(auto))
c[2].metric("For a person", len(queue))
c[3].metric("Total to deposit", f"${m['amount'].sum():,.2f}")

t1, t2, t3, t5, t4 = st.tabs(["For a person", "Ready to import", "Follow-ups", "Deposit totals", "Answer key"])
with t1:
    st.caption("Each one says why it needs a person. Look the best guess and the other candidates up in Raiser's Edge before choosing.")
    qcols = ["scan_id", "deposit_batch", "check_number", "amount", "constituent_id", "confidence", "candidates", "why", "needs_a_person"]
    st.dataframe(queue[qcols], hide_index=True, width="stretch")
    st.download_button("⬇️ Person queue (CSV, IDs only)", queue[qcols].to_csv(index=False), "check_queue_for_review.csv")
with t2:
    st.caption("Matched by barcode, a slip ID the name agrees with, or a full name and ZIP that fit only one donor.")
    gi = M.gift_import(auto)
    st.dataframe(gi, hide_index=True, width="stretch")
    st.download_button("⬇️ Gift file for Raiser's Edge import (CSV, IDs only)", gi.to_csv(index=False), "check_gifts_ready.csv")
with t3:
    f = m[m["follow_up"] != ""][["scan_id", "constituent_id", "fund", "follow_up"]]
    st.dataframe(f, hide_index=True, width="stretch")
with t5:
    st.caption("Tie each batch out against the bank deposit slip before importing. Dollars are the written amount on each check.")
    st.dataframe(M.batch_totals(m), hide_index=True, width="stretch")
with t4:
    if sc:
        st.write(f"**{sc['auto_right']} of {sc['auto']}** checks marked ready to import are correct. "
                 f"The best guess is right for {sc['donor']} of {sc['n']} checks. Appeal right for {sc['appeal']}, amount right for {sc['amount']}.")
        st.caption("Every wrong guess is in the person queue: new donors, name changes and trusts.")
        st.dataframe(sc["wrong"], hide_index=True, width="stretch")
