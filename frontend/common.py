"""Theme, status labels, and CSV export."""
from datetime import datetime

import pandas as pd
import streamlit as st

from engine.scoring import DEVELOPING, GAP, INSUFFICIENT, MASTERED, PROVISIONAL, REVISION

COLORS = {"Mastered": "#218052", MASTERED: "#218052", PROVISIONAL: "#246e66", DEVELOPING: "#296e91", REVISION: "#ad530f",
          GAP: "#aa3137", INSUFFICIENT: "#687570"}

STYLES = """
<style>
[data-testid="stMainBlockContainer"] {max-width:1040px;padding:2.9rem clamp(1.1rem,4vw,3.5rem) 2.5rem;}
[data-testid="stSidebar"] {border-right:1px solid color-mix(in srgb,currentColor 13%,transparent);}
@media(min-width:769px){[data-testid="stSidebar"][aria-expanded="true"] {width:16rem!important;min-width:16rem!important;max-width:16rem!important;}}
[data-testid="stSidebarUserContent"] {padding: .5rem 1.1rem;}
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [role="radiogroup"] {width:100%;}
[data-testid="stSidebar"] h2 {font-size:1.2rem;letter-spacing:-.03em;}
[data-testid="stSidebar"] [role="radiogroup"] {gap:.18rem;}
[data-testid="stSidebar"] [role="radiogroup"] label {width:100%;padding:.4rem .65rem;border-radius:.35rem;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:color-mix(in srgb,var(--st-primary-color,#126558) 15%,transparent);box-shadow:inset 3px 0 var(--st-primary-color,#126558);}
[data-testid="stSidebar"] [role="radiogroup"] label:focus-within {outline:2px solid var(--st-primary-color,#126558);}
.st-key-summary-band {background:var(--st-secondary-background-color);border-radius:.8rem;padding:.95rem 1.4rem;}
[data-testid="stMainBlockContainer"]:has(.st-key-access) {max-width:760px;padding-top:3.3rem;}
.st-key-welcome :is(h1,p) {text-align:center;}
.st-key-welcome .learning-logo {margin-inline:auto;display:grid;}
.st-key-access [data-testid="stForm"] {padding:.35rem 0;}
.st-key-access [data-testid="stVerticalBlockBorderWrapper"] {border-radius:.8rem;}

.st-key-access {margin-inline:auto;}
.learning-logo {display:inline-grid;place-items:center;width:3rem;height:3rem;border-radius:.85rem;background:#0f766e;color:white;font-size:1.8rem;font-weight:700;}
.st-key-access button {min-height:2.65rem;}
.st-key-summary-band [data-testid="stMetricLabel"] p {font-weight:500;}
.st-key-summary-band [data-testid="stMetricValue"] {font-size:1.8rem;font-variant-numeric:tabular-nums;}
.st-key-next-action {border-inline-start:3px solid var(--st-primary-color,#126558);padding:.1rem 1rem;margin:.5rem 0;}
h1,h2,h3 {letter-spacing:-.035em;text-wrap:balance;}
[data-testid="stMain"] h1 {font-size:clamp(1.85rem,3vw,2.4rem);line-height:1.13;padding-bottom:.25rem;}
[data-testid="stMain"] h3 {font-size:1.2rem;}
[data-testid="stForm"] {padding:1.1rem 1.25rem;}
@media(max-width:700px){[data-testid="stMainBlockContainer"]{padding:3.1rem 1rem 2rem;}
.st-key-summary-band {padding:.65rem 1rem;}
.st-key-summary-band [data-testid="stHorizontalBlock"] {flex-wrap:nowrap;gap:.5rem;}
.st-key-summary-band [data-testid="stColumn"] {width:auto;min-width:0;flex:1;}
.st-key-summary-band [data-testid="stMetricLabel"] p {white-space:normal;font-size:.8rem;}}
.st-key-assessment-card [role="radiogroup"] {gap:.5rem;width:100%;align-items:stretch;}
.st-key-assessment-card [role="radiogroup"] label {border:1px solid color-mix(in srgb,currentColor 28%,transparent);border-radius:.45rem;padding:.6rem .8rem;width:100%!important;max-width:100%;}
.st-key-assessment-card [role="radiogroup"] label:has(input:checked) {border-color:var(--st-primary-color);background:color-mix(in srgb,var(--st-primary-color) 10%,transparent);}
.st-key-assessment-card [role="radiogroup"] label:focus-within {outline:2px solid var(--st-primary-color);outline-offset:2px;}
.st-key-assessment-card pre {max-width:100%;overflow:auto;}
</style>
"""


def pct(value):
    return "—" if value is None else f"{value:.0%}"


def local_time(iso):
    return datetime.fromisoformat(iso).astimezone().strftime("%d %b %Y, %H:%M")


def csv_report(rows):
    frame = pd.DataFrame(rows)
    for col in frame.select_dtypes(include=["object", "string"]).columns:
        frame[col] = frame[col].map(
            lambda value: "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
            else value)
    return frame.to_csv(index=False).encode("utf-8-sig")


def show_status(status):
    color = {MASTERED: "green", PROVISIONAL: "blue", DEVELOPING: "blue", REVISION: "orange", GAP: "red", INSUFFICIENT: "gray"}.get(status, "gray")
    st.markdown(f":{color}[**{status}**]")


def activity_table(rows):
    if not rows:
        st.info("Recorded workflow steps will appear here after an assessment or tutor conversation.")
        return
    columns=st.columns(4)
    columns[0].metric("Recorded steps",len(rows))
    columns[1].metric("Fallback steps",sum(bool(r["Fallback"]) for r in rows))
    columns[2].metric("Completed workflows",len({r["Workflow"] for r in rows if r["Workflow_complete"]}))
    failures=sum(r.get("Decision",r.get("Task","")).startswith("Step unavailable (") for r in rows)
    columns[3].metric("Recorded step errors",failures)
    st.caption("Latest 120 recorded steps. Interrupted workflows can have unrecorded steps.")
    st.dataframe(rows,hide_index=True,width="stretch")
