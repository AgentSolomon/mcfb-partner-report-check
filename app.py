"""Problem 4A: monthly partner report check. Run: streamlit run app.py"""
import io

import pandas as pd
import streamlit as st

from common import claude
from common.config import load_config
from kits.partner_reports import checks, people
from kits.partner_reports.schema import FILES

st.set_page_config(page_title="Partner report check", page_icon="✅", layout="wide")
cfg = load_config()
pc = cfg["partner_reports"]
org = cfg["org"]

st.title("✅ Monthly partner report check")
st.caption(f"{org['name']} · catch bad and missing partner reports before the numbers go to leadership and Houston Food Bank")
st.markdown(":orange-background[**Made-up sample data**] · nothing here is a real partner or neighbor · "
            "a person reviews every flag, and nothing writes back to Airtable or Link2Feed")

with st.sidebar:
    st.header("Files")
    st.caption(f"Reads the builder pack exports from `{pc['data_dir']}/`. Upload a file to replace one.")
    ups = {}
    for table, fname in FILES.items():
        u = st.file_uploader(fname, type=["csv", "xlsx"], key=f"u_{table}")
        if u is not None:
            ups[table] = u


@st.cache_data(show_spinner=False)
def _load(_ups_key, _ups):
    return checks.load_pack(overrides=_ups)


p = _load(tuple(sorted((k, v.name, v.size) for k, v in ups.items())), ups)
if p.standin:
    st.warning("Using stand-in files shaped like the builder pack. Drop the real pack CSVs into data/pack/ to use them.", icon="🧪")
if p.import_notes:
    with st.expander(f"Import notes ({len(p.import_notes)})"):
        st.write("\n".join(f"- {n}" for n in p.import_notes))

months = sorted(p.reports["reporting_month"].astype(str).unique())
default = p.reports["reporting_month"].astype(str).mode().iat[0]
month = st.selectbox("Reporting month", months, index=months.index(default))
flags = checks.run_checks(p, month)
tot = checks.totals(p, flags, month)
sc = checks.score(flags, p.answer_key)

fix = flags[flags["severity"] == checks.FIX]
c = st.columns(5)
c[0].metric("Reports in", tot["reports"])
c[1].metric("Ready to send", tot["ready"])
c[2].metric("Held for a fix", tot["reports"] - tot["ready"], help="Reports in = ready to send + held for a fix. Duplicates are removed, and missing reports are counted separately.")
c[3].metric("Missing reports", int((flags["check"] == "No report yet").sum()))
if sc:
    c[4].metric("Planted errors caught", f"{sc['caught']} of {sc['total']}", f"{len(sc['extra'])} extra flags", delta_color="off")

tabs = st.tabs(["Review list", "Totals", "People by ZIP", "Reminders", "Answer key", "How it decides"])

with tabs[0]:
    key = f"sum_{month}_{len(flags)}"
    if st.button("Write summary" + (" with Claude" if claude.available() else "")):
        with st.spinner("Writing..."):
            st.session_state[key] = checks.summary(flags, tot, sc, month)
    if st.session_state.get(key):
        st.info(st.session_state[key])
    sev = st.multiselect("Show", [checks.FIX, checks.CHECK, checks.NOTE], default=[checks.FIX, checks.CHECK])
    view = flags[flags["severity"].isin(sev)]
    st.dataframe(view, hide_index=True, width="stretch", height=min(600, 38 + 35 * len(view)),
                 column_config={"what_to_do": st.column_config.TextColumn(width="large")})

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        flags.to_excel(xw, sheet_name="Review list", index=False)
        tot["table"].to_excel(xw, sheet_name="Totals")
        checks.zip_file(p, flags).to_excel(xw, sheet_name="People by ZIP (forms)", index=False)
    st.download_button("⬇️ Download review sheet (Excel)", buf.getvalue(), f"partner_report_check_{month}.xlsx")

with tabs[1]:
    st.write(f"**{tot['ready']} of {tot['reports']}** reports pass. Reports with a fix-before-sending flag are set aside until someone fixes them.")
    t = tot["table"].copy()
    t["difference"] = t["as_entered"] - t["ready_to_send"]
    st.dataframe(t.style.format("{:,.0f}"), width="stretch")
    st.caption(tot["note"])
    if tot["held"]:
        st.caption("Held: " + ", ".join(tot["held"]))
    st.subheader("People by ZIP, from form reports that passed")
    zf = checks.zip_file(p, flags)
    st.dataframe(zf, hide_index=True, width="stretch")
    st.download_button("⬇️ ZIP file (CSV) for Houston Food Bank", zf.to_csv(index=False), f"people_by_zip_{month}.csv")

with tabs[2]:
    if p.visits is None:
        st.info("Add p4a_visits_deidentified.csv to count unique people.")
    else:
        y, m = map(int, month.split("-"))
        s = pd.Timestamp(year=y, month=m, day=1)
        e = s + pd.DateOffset(months=1) - pd.Timedelta(days=1)
        rng = st.radio("Period", ["This month", "Last 3 months"], horizontal=True)
        if rng == "Last 3 months":
            s = s - pd.DateOffset(months=2)
        h = people.headline(p.visits, s, e)
        k = st.columns(4)
        k[0].metric("Visits", f"{h['visits']:,}")
        k[1].metric("Different people", f"{h['unique_people']:,}")
        k[2].metric("Visits per person", f"{(h['visits'] - h['anonymous']) / max(h['unique_people'], 1):.1f}")
        k[3].metric("Partners (Link2Feed)", h["partners"])
        st.caption(f"Each person is a random key, so we count people once without names. Counts under {pc['small_cell']} show as <{pc['small_cell']}. "
                   "Anonymous visits are counted as visits but can't be counted as people.")
        up = people.unique_people(p.visits, s, e)
        st.dataframe(people.suppress(up), hide_index=True, width="stretch")
        st.download_button("⬇️ Unique people by ZIP (CSV, small counts hidden)", people.suppress(up).to_csv(index=False),
                           f"unique_people_by_zip_{month}.csv")

with tabs[3]:
    st.caption("Drafts only. Staff read, edit and send them from their own phone or email.")
    with st.expander(f"Receipts for reports with nothing to fix ({tot['ready']})"):
        st.caption("A receipt echoes the partner's own numbers back, a last chance to catch a typo.")
        ok = p.reports[(p.reports["reporting_month"] == month) & ~p.reports["report_id"].isin(set(flags.loc[flags["severity"] == checks.FIX, "report_id"]))]
        st.dataframe(pd.DataFrame({"partner_id": ok["partner_id"], "receipt": [checks.receipt(r) for r in ok.itertuples()]}),
                     hide_index=True, width="stretch")
    labels = p.partners.set_index("partner_id")["label"].to_dict()
    who = flags[flags["severity"] != checks.NOTE]
    for pid, items in who.groupby("partner_id"):
        with st.expander(f"{pid} · {labels.get(pid, '')} · {len(items)} item(s)"):
            k = f"rem_{month}_{pid}"
            if k not in st.session_state:
                st.session_state[k] = checks.reminder(pid, labels.get(pid, ""), items, month)
            st.text_area("Draft", st.session_state[k], key=f"ta_{k}", height=120)

with tabs[4]:
    if sc:
        st.write(f"Caught **{sc['caught']} of {sc['total']}** planted errors, with **{len(sc['extra'])}** flags on reports the key says are fine.")
        st.dataframe(sc["table"], hide_index=True, width="stretch")
        if len(sc["extra"]):
            st.subheader("Flags not in the answer key")
            st.dataframe(sc["extra"], hide_index=True, width="stretch")
    else:
        st.info("No answer key loaded.")

with tabs[5]:
    st.markdown(f"""
- **Math in code, words from Claude.** Every flag comes from a fixed rule, so the same files give the same flags no matter who runs it. Claude only writes the summary and reminder drafts, from flag counts and partner IDs.
- **Nothing about a person goes to Claude.** Reports are totals; visits use random keys; ZIP counts under {pc['small_cell']} are hidden in anything shared.
- **A person decides.** Flags are suggestions with a reason. Nothing is changed in Airtable or Link2Feed.
- **Tunable.** Thresholds live in `config/org.yaml` under `partner_reports`: people per household {pc['people_per_household']['min']} to {pc['people_per_household']['max']}, sums may be off by {pc['sum_tolerance']:.0%}, partner due on day {pc['partner_due_day']}, leadership on day {pc['leadership_due_day']}.
""")
    st.dataframe(pd.DataFrame(pc["deadlines"]), hide_index=True)
