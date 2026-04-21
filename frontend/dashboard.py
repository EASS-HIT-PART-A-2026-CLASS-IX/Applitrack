"""Streamlit dashboard for the Job Application Tracker.

Run alongside the FastAPI backend:
    Terminal 1:  uv run uvicorn app.main:app --reload
    Terminal 2:  uv run streamlit run frontend/dashboard.py
"""
from __future__ import annotations

import io
import sys
from datetime import date
from pathlib import Path

# Make the project root importable when Streamlit launches the script directly.
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import streamlit as st

from frontend.client import (
    create_application,
    delete_application,
    health,
    list_applications,
    update_status,
)

# ---------------------------------------------------------------------------
# Page config (must be the first Streamlit call)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Applitrack",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Global styles
# ---------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');

/* ── Streamlit native header bar ──────────────────────────────────── */
[data-testid="stHeader"] {
    background: #0d0d14 !important;
    border-bottom: 1px solid rgba(124, 58, 237, 0.35) !important;
}

/* ── Sticky branded sub-header ────────────────────────────────────── */
.at-header {
    position: sticky;
    top: 0;
    z-index: 90;
    display: flex;
    align-items: center;
    gap: 0.65rem;
    padding: 0.75rem 0 0.85rem 0;
    margin-bottom: 0.75rem;
    background: #0e1117;
    border-bottom: 1px solid rgba(124, 58, 237, 0.22);
}
.at-badge {
    background: #6d28d9;
    color: #fff;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    font-weight: 800;
    font-size: 0.82rem;
    letter-spacing: 0.06em;
    padding: 0.3rem 0.6rem;
    border-radius: 7px;
    user-select: none;
}
.at-name {
    font-family: 'Inter', 'Segoe UI', sans-serif;
    font-weight: 800;
    font-size: 1.2rem;
    letter-spacing: 0.1em;
    color: #ede9fe;
    text-transform: uppercase;
}
.at-tagline {
    margin-left: auto;
    font-size: 0.7rem;
    color: #52525b;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    letter-spacing: 0.04em;
}

/* ── Purple multiselect tags ──────────────────────────────────────── */
span[data-baseweb="tag"] {
    background-color: #5b21b6 !important;
    border-color: #7c3aed !important;
}
span[data-baseweb="tag"] span {
    color: #ede9fe !important;
}
span[data-baseweb="tag"] [data-testid="stIcon"],
span[data-baseweb="tag"] svg {
    color: #c4b5fd !important;
    fill: #c4b5fd !important;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Branded sticky header
# ---------------------------------------------------------------------------
st.markdown("""
<div class="at-header">
    <span class="at-badge">AT</span>
    <span class="at-name">Applitrack</span>
    <span class="at-tagline">Job Application Tracker</span>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Status metadata — ordering and display labels
# ---------------------------------------------------------------------------
STATUS_ORDER = ["applied", "screening", "interview", "offer", "rejected", "withdrawn"]
STATUS_LABEL = {
    "applied":   "Applied",
    "screening": "Screening",
    "interview": "Interview",
    "offer":     "Offer",
    "rejected":  "Rejected",
    "withdrawn": "Withdrawn",
}
ACTIVE_STATUSES = ["applied", "screening", "interview", "offer"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fmt_date(iso: str) -> str:
    """Convert an ISO date string (YYYY-MM-DD) to DD/MM/YYYY for display."""
    try:
        y, m, d = iso.split("-")
        return f"{d}/{m}/{y}"
    except Exception:
        return iso


def _render_table(df: pd.DataFrame, center_cols: list[str]) -> None:
    """Render a DataFrame as an HTML table with specific columns center-aligned."""
    th = "padding: 6px 14px; border-bottom: 1px solid rgba(128,128,128,0.35); font-weight: 600;"
    td = "padding: 6px 14px; border-bottom: 1px solid rgba(128,128,128,0.15);"

    headers = "".join(
        f"<th style='{th} text-align: {'center' if col in center_cols else 'left'}'>{col}</th>"
        for col in df.columns
    )
    rows = ""
    for _, row in df.iterrows():
        cells = "".join(
            f"<td style='{td} text-align: {'center' if col in center_cols else 'left'}'>"
            f"{'' if pd.isna(val) else val}</td>"
            for col, val in zip(df.columns, row)
        )
        rows += f"<tr>{cells}</tr>"

    html = (
        "<table style='width: 100%; border-collapse: collapse; font-size: 0.9rem;'>"
        f"<thead><tr>{headers}</tr></thead>"
        f"<tbody>{rows}</tbody>"
        "</table>"
    )
    st.markdown(html, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Cached data fetching — cache is cleared explicitly after every write
# ---------------------------------------------------------------------------

@st.cache_data(ttl=30)
def fetch_applications() -> list[dict]:
    return list_applications()


# ---------------------------------------------------------------------------
# API health banner
# ---------------------------------------------------------------------------
try:
    api_status = health()
    st.success(f"API connected — {api_status.get('app', 'Job Tracker')} is running")
except Exception:
    st.error(
        "Cannot reach the API at http://localhost:8000. "
        "Start it with: `uv run uvicorn app.main:app --reload`"
    )
    st.stop()

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
all_apps: list[dict] = fetch_applications()

# ---------------------------------------------------------------------------
# Summary metrics
# ---------------------------------------------------------------------------
total = len(all_apps)
active = sum(1 for a in all_apps if a["status"] in ACTIVE_STATUSES)
offers = sum(1 for a in all_apps if a["status"] == "offer")
rejected = sum(1 for a in all_apps if a["status"] == "rejected")

_card = (
    "<div style='"
    "background:#13111c;"
    "border:1px solid rgba(124,58,237,0.38);"
    "border-radius:12px;"
    "padding:1.1rem 1rem;"
    "text-align:center;"
    "box-shadow:0 0 20px rgba(109,40,217,0.1);"
    "'>"
    "<div style='color:#a78bfa;font-size:0.68rem;font-weight:700;"
    "letter-spacing:0.1em;text-transform:uppercase;margin-bottom:0.5rem'>{label}</div>"
    "<div style='color:#ede9fe;font-size:2.1rem;font-weight:700;line-height:1'>{value}</div>"
    "</div>"
)

_metrics = [
    ("Total applications", total),
    ("Active pipeline",    active),
    ("Offers received",    offers),
    ("Rejected",           rejected),
]
cols = st.columns(4)
for col, (label, value) in zip(cols, _metrics):
    col.markdown(_card.format(label=label, value=value), unsafe_allow_html=True)

st.divider()

# ---------------------------------------------------------------------------
# Sidebar — filters
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Filters")
    selected_statuses: list[str] = st.multiselect(
        "Status",
        options=STATUS_ORDER,
        default=STATUS_ORDER,
        format_func=lambda s: STATUS_LABEL.get(s, s),
        help="Show only applications with these statuses.",
    )
    search_term = st.text_input("Search company / position", placeholder="e.g. Google")
    st.caption("Filters apply to the table below.")

# ---------------------------------------------------------------------------
# Filter applications
# ---------------------------------------------------------------------------
displayed = all_apps
if selected_statuses:
    displayed = [a for a in displayed if a["status"] in selected_statuses]
if search_term:
    term = search_term.lower()
    displayed = [
        a for a in displayed
        if term in a["company"].lower() or term in a["position"].lower()
    ]

# ---------------------------------------------------------------------------
# Applications table
# ---------------------------------------------------------------------------
st.subheader(f"Applications ({len(displayed)} shown)")

if not displayed:
    st.info("No applications match your filters. Adjust the sidebar or add a new application below.")
else:
    df = pd.DataFrame(displayed)[["id", "company", "position", "status", "applied_date", "notes"]]
    df["status"] = df["status"].map(lambda s: STATUS_LABEL.get(s, s))
    df["applied_date"] = df["applied_date"].map(_fmt_date)
    df.rename(
        columns={
            "id": "ID",
            "company": "Company",
            "position": "Position",
            "status": "Status",
            "applied_date": "Applied",
            "notes": "Notes",
        },
        inplace=True,
    )
    _render_table(df, center_cols=["ID"])

if st.button("Refresh data"):
    fetch_applications.clear()
    st.rerun()

st.divider()

# ---------------------------------------------------------------------------
# Add a new application
# ---------------------------------------------------------------------------
with st.expander("Add new application", expanded=(total == 0)):
    st.markdown(
        "Fill in the fields below and click **Save** to record a new job application."
    )
    with st.form("add_application", clear_on_submit=True):
        f_company = st.text_input("Company *", placeholder="e.g. Stripe")
        f_position = st.text_input("Position *", placeholder="e.g. Backend Engineer")
        f_date = st.date_input(
            "Date applied *",
            value=date.today(),
            max_value=date.today(),
            format="DD/MM/YYYY",
            help="Cannot be in the future.",
        )
        f_status = st.selectbox(
            "Initial status",
            options=ACTIVE_STATUSES,
            format_func=lambda s: STATUS_LABEL.get(s, s),
        )
        f_notes = st.text_area("Notes (optional)", placeholder="Referred by a friend, recruiter contact, etc.")
        submitted = st.form_submit_button("Save application")

    if submitted:
        if not f_company.strip() or not f_position.strip():
            st.warning("Company and position are required.")
        else:
            try:
                new_app = create_application(
                    company=f_company.strip(),
                    position=f_position.strip(),
                    applied_date=str(f_date),
                    status=f_status,
                    notes=f_notes.strip() or None,
                )
                fetch_applications.clear()
                st.success(
                    f"Saved **{new_app['position']}** at **{new_app['company']}** "
                    f"(ID {new_app['id']})."
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save application: {exc}")

st.divider()

# ---------------------------------------------------------------------------
# Update application status
# ---------------------------------------------------------------------------
with st.expander("Update application status"):
    st.markdown(
        "Select an application and choose its new status. "
        "Use this to advance through the pipeline or mark as rejected/withdrawn."
    )
    if not all_apps:
        st.info("No applications yet.")
    else:
        app_options = {
            f"#{a['id']} — {a['company']} · {a['position']} ({a['status']})": a["id"]
            for a in all_apps
        }
        selected_label = st.selectbox("Application", options=list(app_options.keys()))
        selected_id = app_options[selected_label]

        current_status = next(a["status"] for a in all_apps if a["id"] == selected_id)
        new_status = st.selectbox(
            "New status",
            options=STATUS_ORDER,
            index=STATUS_ORDER.index(current_status),
            format_func=lambda s: STATUS_LABEL.get(s, s),
        )
        if st.button("Apply status update"):
            if new_status == current_status:
                st.info("Status is already set to that value.")
            else:
                try:
                    updated = update_status(selected_id, new_status)
                    fetch_applications.clear()
                    st.success(
                        f"Updated #{updated['id']} to **{STATUS_LABEL.get(new_status, new_status)}**."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Update failed: {exc}")

st.divider()

# ---------------------------------------------------------------------------
# Delete application
# ---------------------------------------------------------------------------
with st.expander("Delete application"):
    st.markdown(
        "Permanently remove an application record. This action cannot be undone."
    )
    if not all_apps:
        st.info("No applications yet.")
    else:
        del_options = {
            f"#{a['id']} — {a['company']} · {a['position']}": a["id"]
            for a in all_apps
        }
        del_label = st.selectbox("Select to delete", options=list(del_options.keys()), key="del_select")
        del_id = del_options[del_label]
        if st.button("Delete", type="primary"):
            try:
                delete_application(del_id)
                fetch_applications.clear()
                st.success(f"Deleted application #{del_id}.")
                st.rerun()
            except Exception as exc:
                st.error(f"Delete failed: {exc}")

st.divider()

# ---------------------------------------------------------------------------
# Export to CSV  (the "one small extra")
# ---------------------------------------------------------------------------
st.subheader("Export to CSV")
st.markdown(
    "Download the currently filtered applications as a CSV file — "
    "useful for keeping a local backup or sharing your pipeline."
)

if not displayed:
    st.info("No data to export — adjust your filters first.")
else:
    export_df = pd.DataFrame(displayed)[
        ["id", "company", "position", "status", "applied_date", "notes"]
    ]
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"Download {len(export_df)} application(s) as CSV",
        data=io.BytesIO(csv_bytes),
        file_name="job_applications.csv",
        mime="text/csv",
        help="Downloads the rows currently visible in the table above.",
    )
