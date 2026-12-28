"""Run from this directory with python -m streamlit run app.py."""
from html import escape
from pathlib import Path
import os
import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from procurement import aggregate, clean_orders
from scoring_model import CRITERIA, PROFILES, DEFAULT, rank_suppliers, sweep, validate, winners
from storage import history, session_history
from views import COLORS, bars, comparison, export_csv, panel, recommendation

ROOT = Path(__file__).parent
st.set_page_config(page_title="SS-DSS | Supplier selection", layout="wide",
                   initial_sidebar_state="expanded", page_icon="📊")
st.html("<style>"+(ROOT/"style.css").read_text(encoding="utf-8")+"</style>")
state = st.session_state
# Only run.py explicitly opts in to a local, single-user SQLite archive.
LOCAL = os.environ.get("SSDSS_LOCAL_SQLITE") == "1"
archive_note = ("Saved to the local SQLite database on this computer." if LOCAL else
                "Runs stay in this browser session only. Export a CSV before leaving or refreshing.")


def snapshots(snapshot=None):
    if LOCAL:
        return history(snapshot)
    return session_history(state, snapshot)


def set_profile():
    if state.profile in PROFILES:
        for c, value in PROFILES[state.profile].items():
            state["weight_"+c] = value


def custom():
    state.profile = "Custom"


def reset():
    state.profile = "Balanced"
    set_profile()


@st.dialog("Edit supplier offers", width="large")
def edit_offers(offers):
    st.caption("Use euros, calendar days and ratings from 0 to 10. Add or remove rows as needed. Edits last for this session.")
    with st.form("offer_form"):
        changed = st.data_editor(offers, hide_index=True, num_rows="dynamic", width="stretch",
                    column_config={"Supplier":st.column_config.TextColumn(required=True)})
        if st.form_submit_button("Apply changes", type="primary"):
            try:
                state.edited = validate(changed)
                st.rerun()
            except ValueError as error:
                st.error(str(error))


def load_data():
    source = st.selectbox("Data source", ["TechVision offers", "Kaggle orders", "Upload CSV"])
    upload = None
    if source == "Upload CSV":
        if not LOCAL:
            st.caption("Use non-confidential sample data. Uploaded files are processed on the server.")
        upload = st.file_uploader("Offers or purchase orders", type="csv")
        st.download_button("Offer template", (ROOT/"data/techvision.csv").read_bytes(),
                           "offers.csv", "text/csv")
        if upload is None:
            st.info("Select a CSV with the offer template or procurement columns.")
            st.stop()
        source = "Uploaded CSV / " + upload.name
        df = pd.read_csv(upload, dtype=str, keep_default_na=False)
    else:
        file = "techvision.csv" if source == "TechVision offers" else "procurement.csv"
        df = pd.read_csv(ROOT/"data"/file, dtype=str, keep_default_na=False)
    df.columns = df.columns.str.strip()
    if df.columns.duplicated().any():
        raise ValueError("CSV headers must be unique.")
    if not LOCAL and "Supplier" in df and df.Supplier.nunique() > 100:
        raise ValueError("Use up to 100 suppliers in the hosted dashboard. For larger files, run locally.")
    if "PO_ID" in df.columns or "Order_Status" in df.columns:
        data = clean_orders(df)
        if data.empty:
            raise ValueError("No orders found.")
        category = st.selectbox("Product category", sorted(data.Item_Category.unique()))
        metrics, audit = aggregate(data, category)
        st.caption(f"{len(data):,} orders in file · {audit.Delivered.sum()} delivered in this category")
        if len(metrics) < 2:
            st.warning("Fewer than two suppliers have all four indicators. Select another category.")
            st.dataframe(audit, hide_index=True)
            st.stop()
        return metrics, f"{source} / {category}", audit, data
    if upload is None:
        st.caption("TechVision Solutions GmbH · 100 laptops · Fictional offers using procurement dataset names")
    else:
        st.caption("Total price in euros · Lead time in days · Ratings out of 10")
    if upload is None and "edited" in state:
        return state.edited, "TechVision / edited offers", None, None
    return validate(df), source, None, None


with st.sidebar:
    st.html("""<div class="brand"><div>SS-DSS<small>Smart Supplier Selection</small></div></div>""")
    try:
        metrics, source, audit, data = load_data()
    except (ValueError, UnicodeError, pd.errors.ParserError) as error:
        st.error(str(error))
        st.stop()
    st.divider()
    st.html('<div class="eyebrow">Decision weights</div>')
    st.selectbox("Weight profile", [*PROFILES, "Custom"], key="profile", on_change=set_profile)
    weights = {}
    for c in CRITERIA:
        key = "weight_"+c
        weights[c] = st.slider(c, 0, 100, value=DEFAULT[c], key=key, format="%d%%", on_change=custom)
    total = sum(weights.values())
    if total == 100:
        st.html('<div class="sum"><span>Total weight</span><strong>100%</strong></div>')
    else:
        st.warning(f"Total {total}%. Adjust by {100-total:+d} percentage points.")
    st.button("Reset weights", on_click=reset, width="stretch")
    st.caption("Decision Support Systems  ·  Arkesha")

orders = audit is not None
limit = 100 if orders else 10
context = source if orders or source != "TechVision offers" else "TechVision Solutions GmbH / 100 laptops"
title_col, actions = st.columns([1.7, 1], vertical_alignment="center")
title_col.html(f"""<div class="eyebrow">{escape(context)}</div>
<div class="pageTitle">Supplier selection</div>""")
if total != 100:
    st.warning("Set the four weights to a total of 100% to recalculate the ranking.")
    st.stop()
try:
    result = rank_suppliers(metrics, weights, limit)
except ValueError as error:
    st.error(str(error))
    st.stop()
snapshot = dict(source=source, weights=weights, rows=result.to_dict("records"),
                counts=audit.to_dict("records") if orders else None)
with actions:
    save, export = st.columns(2)
    if save.button("Save run", help=archive_note, icon=":material/bookmark_add:", width="stretch"):
        try:
            snapshots(snapshot)
            st.toast(archive_note)
        except (OSError, sqlite3.Error) as error:
            st.error(str(error))
    export.download_button("Export CSV", export_csv(snapshot), "ranking.csv", "text/csv",
                           type="primary", width="stretch")
if orders:
    st.caption("Historical results by category. Confirm current quotes and specifications before purchasing.")
    if not audit.Eligible.all():
        st.warning("Excluded for insufficient evidence: "+", ".join(audit.loc[~audit.Eligible,"Supplier"]))

overview, sensitivity, evidence, archive = st.tabs(["Overview", "What-if analysis", "Data & model", "Saved runs"])
with overview:
    recommendation(result)
    with st.container(border=True, key="panel_chart"):
        panel("Supplier ranking", "Each coloured segment shows the points earned for one criterion.")
        bars(result, weights)
    with st.container(border=True, key="panel_comparison"):
        text = ("Mean negotiated unit price, defect-free units, average lead time and order compliance."
                if orders else "Lower prices and shorter delivery times earn more points. Higher ratings earn more points.")
        panel("Supplier comparison", text)
        comparison(result, orders)
    st.caption("The purchasing manager makes the final decision. Review the data and any mandatory requirements first.")

with sensitivity:
    with st.container(border=True, key="panel_cases"):
        panel("How priorities change the recommendation", "Weights are shown as percentages. Each row uses the same suppliers.")
        cases = []
        for label, w in {"Current": weights, **PROFILES}.items():
            r = rank_suppliers(metrics, w, limit)
            cases.append({"Profile":label, **w, "First place":winners(r), "Score":round(r.Total.iloc[0], 2)})
        st.dataframe(pd.DataFrame(cases), hide_index=True, width="stretch")
        st.caption("Use the sidebar to apply a profile. Joint leaders have equal scores before display rounding.")
    with st.container(border=True, key="panel_sweep"):
        panel("Sensitivity to one weight")
        criterion = st.selectbox("Vary a criterion", CRITERIA)
        st.caption("The other weights keep their proportions. If all three were zero, they share the remaining weight equally.")
        curves = sweep(metrics, weights, criterion, limit)
        fig = go.Figure()
        for i, supplier in enumerate(curves.columns):
            fig.add_scatter(x=curves.index, y=curves[supplier], name=escape(supplier), mode="lines",
                            line_color=COLORS[i % len(COLORS)], hovertemplate="%{y:.2f}")
        fig.add_vline(x=weights[criterion], line_dash="dot", line_color="#456879")
        fig.update_layout(xaxis_title=criterion+" weight (%)", yaxis_title="Weighted score",
                          hovermode="x unified", height=360, margin=dict(t=48,b=55,l=60,r=15),
                          legend=dict(orientation="h",y=1.14), plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig, theme=None, width="stretch", config={"displayModeBar":False})
        st.caption("The dotted line marks your setting. Scores are sampled every 5 percentage points.")
        with st.expander("View scores at each step"):
            st.dataframe(curves.round(2), width="stretch")

with evidence:
    if orders:
        with st.container(border=True, key="panel_input"):
            panel("Evidence by supplier", "Counts show how many delivered orders contributed to each measure. One valid order per criterion is the minimum for inclusion.")
            st.dataframe(audit, hide_index=True, width="stretch")
            st.write("**Price** uses the mean negotiated price per order, assumed to be a unit price. Currency is unspecified.")
            st.write("**Quality** is the percentage of units without reported defects, using only orders with valid counts.")
            st.write("**Delivery** is mean calendar days from order to delivery. Missing dates and negative intervals are excluded.")
            st.write("**Reliability** uses the share of known compliance responses marked Yes. This proxy measures compliance only.")
            st.caption("Cancelled, pending and partially delivered orders are excluded. Small samples and different items within a category can distort comparisons.")
            with st.expander("Inspect purchase orders across all categories"):
                st.dataframe(data, hide_index=True)
            st.markdown("[Shahriar Kabir · Procurement KPI Analysis Dataset](https://www.kaggle.com/datasets/shahriarkabir/procurement-kpi-analysis-dataset) · bundled dataset")
    else:
        with st.container(border=True, key="panel_input"):
            panel("Offer data", "Total price in euros, delivery in days and ratings from 0 to 10.")
            if source in ("TechVision offers", "TechVision / edited offers"):
                left, right = st.columns(2)
                if left.button("Edit offers", width="stretch"):
                    edit_offers(metrics)
                if right.button("Restore slide values", width="stretch", disabled="edited" not in state):
                    del state.edited
                    st.rerun()
            st.dataframe(metrics, hide_index=True, width="stretch")
            safe = metrics.copy()
            safe["Supplier"] = safe.Supplier.map(lambda v: "'" + v if v.startswith(("=", "+", "-", "@")) else v)
            st.download_button("Download offers", safe.to_csv(index=False), "offers.csv", "text/csv")
    with st.container(border=True, key="panel_math"):
        panel("Weighted scoring model", "Each score is relative to the eligible suppliers in this comparison.")
        st.write("**Price and delivery** use 100 × (maximum − value) / (maximum − minimum).")
        st.write("**Quality and reliability** use 100 × (value − minimum) / (maximum − minimum).")
        st.caption("Identical values give everyone 100 for that criterion. Adding or removing a supplier can change the range and the ranking.")
        selected = st.selectbox("Show the calculation for", list(result.Supplier))
        row = result.loc[result.Supplier == selected].iloc[0]
        breakdown = pd.DataFrame([{"Criterion":c, "Input":row[c], "Minimum":metrics[c].min(),
                                    "Maximum":metrics[c].max(), "Score":row[c+" score"],
                                    "Weight (%)":weights[c], "Points":row[c+" points"]} for c in CRITERIA])
        st.dataframe(breakdown.round(4), hide_index=True, width="stretch")
        st.write("Each contribution equals score × weight / 100. The total uses unrounded points.")
        st.code(" + ".join(f"{n:.2f}" for n in breakdown.Points)+f" ≈ {row.Total:.2f} / 100")
with archive:
    with st.container(border=True, key="panel_history"):
        panel("Saved runs", archive_note)
        if not LOCAL:
            st.caption("The most recent 20 runs are available in this tab.")
            if state.get("saved_runs") and st.button("Clear session history"):
                state.pop("saved_runs", None)
                st.rerun()
        try:
            saved = snapshots()
        except (OSError, sqlite3.Error) as error:
            st.error(str(error))
            saved = []
        if not saved:
            st.caption("No saved comparisons yet.")
        else:
            ix = st.selectbox("Choose a saved run", range(len(saved)),
                format_func=lambda i: f"#{saved[i][0]} · {saved[i][1]} UTC · {saved[i][2]['source']}")
            previous = saved[ix][2]
            st.text("   ·   ".join(f"{k} {v}%" for k,v in previous["weights"].items()))
            comparison(pd.DataFrame(previous["rows"]), previous["counts"] is not None)
            if previous["counts"] is not None:
                st.dataframe(pd.DataFrame(previous["counts"]), hide_index=True)
            st.download_button("Export saved ranking", export_csv(previous), "saved_ranking.csv", "text/csv")
