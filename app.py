"""Read-only campaign viewer: streamlit run app.py"""
import sys
import tempfile
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))
from campaignlens import pictures, queries  # noqa: E402
from campaignlens.cli import default_store  # noqa: E402
from campaignlens.export import GLOSSARY, NAMES, export, show, show_change  # noqa: E402
from campaignlens.queries import RATIOS, TOTALS, Filters  # noqa: E402
from campaignlens.store import Store  # noqa: E402

ALL = "All"
COLOURS = ["#d4ff3a", "#8fe3ff", "#ffb03a"]
JUMP, JUMP_COLOUR = "Above its limit", "#ff3d81"

st.set_page_config(page_title="CampaignLens", layout="wide")
st.html("<style>h1, h2, h3 { font-stretch: 118%; } [data-testid=stCaptionContainer] { opacity: 1; } [data-testid=stCaptionContainer] * { color: #fff !important; opacity: 1; }"
        " [data-testid=stTable] th { color: #d4ff3a; } [data-testid=stMetric] { background: #0b1240; }</style>")
st.title("Where the money went")

store = Store(default_store())


def measure_table(rows, **keys):
    return pd.DataFrame([{**{title: r[key] for key, title in keys.items()},
                          **{NAMES[m]: show(m, r[m]) for m in TOTALS + RATIOS}} for r in rows])


def reset_filters(first, last):
    # Deleting widget keys leaves the old selections visible in the browser.
    st.session_state.update(period=(first, last), channel=ALL, campaign=ALL, segment=ALL)


@st.cache_data(show_spinner="Preparing files")
def workbook(snapshot_id, filters):
    with tempfile.TemporaryDirectory() as folder:
        export(store, filters, Path(folder) / "out")
        return tuple((Path(folder) / "out" / name).read_bytes() for name in ("rows.csv", "workbook.xlsx", "report.html"))


def page(snapshot):
    st.caption(f"Simulated data. Snapshot {snapshot['snapshot_id']}, refreshed {snapshot['loaded_at']}.")
    with store.connect() as db:
        campaigns = dict(db.execute("SELECT campaign_id, name FROM campaigns ORDER BY 1").fetchall())
        channels = [r[0] for r in db.execute("SELECT DISTINCT channel FROM campaigns ORDER BY 1").fetchall()]
        segments = [r[0] for r in db.execute("SELECT DISTINCT segment FROM performance ORDER BY 1").fetchall()]
        first, last = snapshot["first_day"], snapshot["last_day"]
        a, b, c, d = st.columns(4)
        period = a.date_input("Period", (first, last), first, last, key="period")
        channel = b.selectbox("Channel", [ALL, *channels], key="channel")
        campaign = c.selectbox("Campaign", [ALL, *campaigns], key="campaign",
                               format_func=lambda i: f"{i}, {campaigns[i]}" if i in campaigns else i)
        segment = d.selectbox("Segment", [ALL, *segments], key="segment")
        st.button("Reset filters", on_click=reset_filters, args=(first, last))
        if len(period) != 2:
            st.info("Choose an end date to see the figures.")
            return
        filters = Filters(*period, *(None if v == ALL else v for v in (channel, campaign, segment)))
        total = queries.summary(db, filters)
        if not total["rows"]:
            st.warning("No data matches these filters. Reset them or widen the period.")
            return

        change = queries.compare(db, filters)
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            for m in ("spend_inr", "revenue_inr", "conversions", "ctr", "cpa", "roas"):
                st.metric(NAMES[m], show(m, total[m]),
                          None if change["reason"] else show_change(m, change["changes"][m]),
                          delta_color="off", border=True, width=155)
        before = f"{change['period'].start} to {change['period'].end}"
        st.caption(f"No change is shown against {before}. {change['reason']}" if change["reason"]
                   else f"Changes are against {before}.")

        alerts, gaps = queries.anomalies(db, filters), queries.missing(db, filters)
        st.subheader("Daily spend by channel")
        jumps = {(alert["day"], alert["channel"]) for alert in alerts}
        points = pd.DataFrame([{"Date": pd.Timestamp(r["day"]), "Channel": r["channel"], "Spend": float(r["spend_inr"]),
                                "Colour": JUMP if (r["day"], r["channel"]) in jumps else r["channel"]}
                               for r in queries.summary(db, filters, "day", "channel")])
        # No bound scales: wheel and touch gestures should scroll the report.
        plot = alt.Chart(points).mark_bar(binSpacing=.6).encode(
            x=alt.X("yearmonthdate(Date):T", title=None, axis=alt.Axis(grid=False, format="%d %b")),
            y=alt.Y("Spend:Q", title="Spend, ₹"),
            color=alt.Color("Colour:N", title=None, legend=alt.Legend(orient="top"),
                            scale=alt.Scale(domain=[*channels, JUMP], range=[*COLOURS[:len(channels)], JUMP_COLOUR])),
            tooltip=[alt.Tooltip("Date:T", format="%d %b %Y"), "Channel:N", alt.Tooltip("Spend:Q", format=",.2f")],
        ).properties(height=360)
        st.altair_chart(plot)

        st.subheader("Money in, money back")
        st.caption("The dark disc is what a campaign cost. The coloured one is the revenue it brought.")
        by_campaign = queries.summary(db, filters, "campaign_id", "name")
        discs = pictures.discs([(r["name"], r["spend_inr"], r["revenue_inr"]) for r in by_campaign])
        st.markdown(discs, unsafe_allow_html=True)  # st.html drops SVG; the names are escaped
        st.subheader("Comparison")
        for title, key in (("Channel", "channel"), ("Segment", "segment")):
            st.table(measure_table(queries.summary(db, filters, key), **{key: title}).set_index(title))
        st.table(measure_table(by_campaign, campaign_id="ID", name="Campaign").set_index("ID"))

        st.subheader("Spend alerts")
        st.caption("Based on each campaign's total daily spend, whatever segment is chosen.")
        for alert in alerts:
            st.warning(f"{alert['day']}, {alert['name']}: {show('spend_inr', alert['spend_inr'])}, above "
                       f"{show('spend_inr', alert['threshold_inr'])} (twice the mean of the previous seven "
                       "complete active days).")
        if not alerts:
            st.write("No day passed twice the mean of the seven complete active days before it.")
        st.subheader("Completeness")
        if gaps:
            st.warning(f"{len(gaps)} active day and segment combinations have no data.")
            st.table(pd.DataFrame(gaps))
        else:
            st.write("Every active day has data.")
        with st.expander("Daily breakdown", expanded=campaign != ALL):
            st.dataframe(measure_table(queries.summary(db, filters, "day"), day="Date"), hide_index=True)

    files = workbook(snapshot["snapshot_id"], filters)
    for column, label, data, name in zip(st.columns(3), ("Rows (CSV)", "Workbook (Excel)", "Report (HTML)"), files,
                                         ("rows.csv", "workbook.xlsx", "report.html")):
        column.download_button(label, data, file_name=f"campaignlens_{name}")
    with st.expander("Glossary"):
        for term, meaning in GLOSSARY.items():
            st.write(f"**{term}:** {meaning}")


try:
    if store.snapshot():
        with store.connect():  # hold one reader open so a refresh cannot swap the data mid-page
            page(store.snapshot())
    else:
        st.info("No data has been loaded yet. Run `python run.py demo`, then reload this page.")
except (duckdb.Error, OSError):
    st.error("The data could not be read. A refresh may be running. Nothing was changed.")
    st.button("Try again")
