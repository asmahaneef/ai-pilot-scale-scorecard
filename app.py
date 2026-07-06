"""
app.py - AI Pilot-to-Scale Value Scorecard

A per-initiative decision gate: should an already-piloted AI initiative
SCALE, be REDESIGNED, or stay ON HOLD in pilot?

This file is orchestration only. All scoring lives in scoring_config.py.
"""

import streamlit as st
import plotly.graph_objects as go

import scoring_config as sc

st.set_page_config(
    page_title="AI Pilot-to-Scale Value Scorecard",
    page_icon="📊",
    layout="wide",
)

LIKERT_HELP = "1 = strongly disagree / not true, 5 = strongly agree / fully true"


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.title("AI Pilot-to-Scale Value Scorecard")
st.markdown(
    "A per-initiative **decision gate** for a specific AI pilot: should it **scale**, "
    "be **redesigned**, or **stay in pilot**? This is not a generic AI-readiness survey. "
    "It scores one already-piloted initiative across eight dimensions, applies hard "
    "governance and risk gates, and returns a defensible recommendation."
)

with st.expander("Why this exists (the research)", expanded=False):
    st.markdown(
        "Most enterprise AI pilots never deliver scaled value. The bands and gates in "
        "this tool are calibrated against that reality:"
    )
    for b in sc.BENCHMARKS:
        st.markdown(f"- **{b['source']}:** {b['stat']}")

st.divider()


# ---------------------------------------------------------------------------
# Sidebar: initiative name + how scoring works
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("Initiative")
    initiative_name = st.text_input("Initiative name", value="Untitled AI Initiative")

    st.header("How scoring works")
    st.markdown(
        "- Each dimension = 3 statements rated 1-5, averaged and mapped to 0-100.\n"
        "- **Weighted score** = the six non-gate dimensions only.\n"
        "- **Governance** and **Risk & Compliance** are *gates*, not weighted:\n"
        "  - either gate < 20 → **Hold** (hard fail)\n"
        "  - either gate < 45 → capped at **Redesign**\n"
        "- Otherwise: ≥75 Scale, 50-74 Redesign, <50 Hold."
    )
    st.caption(
        "Weights: Executive Ownership 20%, Value Tracking 18%, Data Readiness 17%, "
        "Adoption / Workflow / Cost Visibility 15% each."
    )


# ---------------------------------------------------------------------------
# CSV upload section (Adoption + Cost Visibility)
# ---------------------------------------------------------------------------

st.header("1. Optional: measure Adoption and Cost Visibility from real data")
st.markdown(
    "Most dimensions are organizational judgment calls that can only be self-reported. "
    "Two are genuinely computable from data. Upload a CSV to replace the sliders for "
    "these dimensions, or skip to self-report them below."
)

csv_col1, csv_col2 = st.columns(2)

adoption_from_csv = None
cost_from_csv = None

with csv_col1:
    st.subheader("Adoption — usage log")
    st.caption("Columns: `date`, `user_id`, `interactions`")
    usage_file = st.file_uploader(
        "Upload usage log CSV", type=["csv"], key="usage_csv"
    )
    if usage_file is not None:
        try:
            adoption_from_csv = sc.score_adoption_from_csv(usage_file)
            st.success(f"Adoption measured from data: {adoption_from_csv['score']:.0f}/100")
            with st.expander("Adoption computation detail"):
                st.json(adoption_from_csv["detail"])
        except sc.CSVScoreError as e:
            st.error(f"Could not score adoption CSV: {e}")
            adoption_from_csv = None

with csv_col2:
    st.subheader("Cost Visibility — cost/usage log")
    st.caption("Columns: `date`, `cost`, and `interactions` or `tokens`")
    cost_file = st.file_uploader(
        "Upload cost log CSV", type=["csv"], key="cost_csv"
    )
    if cost_file is not None:
        try:
            cost_from_csv = sc.score_cost_visibility_from_csv(cost_file)
            st.success(f"Cost Visibility measured from data: {cost_from_csv['score']:.0f}/100")
            with st.expander("Cost Visibility computation detail"):
                st.json(cost_from_csv["detail"])
        except sc.CSVScoreError as e:
            st.error(f"Could not score cost CSV: {e}")
            cost_from_csv = None

st.divider()


# ---------------------------------------------------------------------------
# Slider questionnaire
# ---------------------------------------------------------------------------

st.header("2. Rate the initiative")
st.caption(LIKERT_HELP)

dimension_scores = {}
measured_flags = {}  # dimension -> "measured" | "self-reported"

for dim_name, meta in sc.DIMENSIONS.items():
    # Decide whether this dimension is measured from CSV
    measured = None
    if dim_name == "Adoption" and adoption_from_csv is not None:
        measured = adoption_from_csv["score"]
    elif dim_name == "Cost Visibility" and cost_from_csv is not None:
        measured = cost_from_csv["score"]

    gate_tag = " — GATE" if meta["gate"] else ""
    weight_tag = "" if meta["gate"] else f" · weight {int(meta['weight']*100)}%"

    with st.container(border=True):
        left, right = st.columns([3, 1])
        with left:
            st.subheader(f"{dim_name}{gate_tag}")
            st.caption(f"{'GATE dimension' if meta['gate'] else 'Weighted dimension'}{weight_tag}")

        if measured is not None:
            measured_flags[dim_name] = "measured"
            dimension_scores[dim_name] = measured
            with right:
                st.metric("From data", f"{measured:.0f}/100")
            st.info(
                "Measured from your uploaded CSV — sliders below are disabled for this "
                "dimension.",
                icon="📈",
            )
            for i, q in enumerate(meta["questions"]):
                st.markdown(f"~~{q}~~")
        else:
            measured_flags[dim_name] = "self-reported"
            responses = []
            for i, q in enumerate(meta["questions"]):
                val = st.slider(
                    q,
                    min_value=1,
                    max_value=5,
                    value=3,
                    key=f"{dim_name}__q{i}",
                    help=LIKERT_HELP,
                )
                responses.append(val)
            dimension_scores[dim_name] = sc.dimension_score_from_likert(responses)
            with right:
                st.metric("Self-reported", f"{dimension_scores[dim_name]:.0f}/100")

st.divider()


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

st.header("3. Result")

rec = sc.recommend(dimension_scores)

# Recommendation banner
st.markdown(
    f"""
    <div style="background:{rec.color};padding:20px 24px;border-radius:10px;color:white;">
      <div style="font-size:14px;text-transform:uppercase;letter-spacing:1px;opacity:0.85;">
        {initiative_name}
      </div>
      <div style="font-size:30px;font-weight:700;margin-top:4px;">{rec.label}</div>
      <div style="font-size:16px;margin-top:8px;opacity:0.95;">
        Weighted readiness score: {rec.weighted_score:.0f}/100
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown(f"**Why:** {rec.summary}")

# Gate callouts
st.subheader("Gate status")
gate_cols = st.columns(len(sc.GATE_DIMENSIONS))
GATE_LABEL = {
    "pass": ("PASS", "✅", "This gate is satisfied."),
    "soft-fail": ("SOFT FAIL", "⚠️", "Below 45 — caps recommendation at Redesign."),
    "hard-fail": ("HARD FAIL", "⛔", "Below 20 — forces Hold in Pilot regardless of value."),
}
for col, gate in zip(gate_cols, sc.GATE_DIMENSIONS):
    status = rec.gate_status[gate]
    label, icon, note = GATE_LABEL[status]
    with col:
        st.metric(f"{gate}", f"{dimension_scores[gate]:.0f}/100")
        if status == "pass":
            st.success(f"{icon} {label} — {note}")
        elif status == "soft-fail":
            st.warning(f"{icon} {label} — {note}")
        else:
            st.error(f"{icon} {label} — {note}")

# Radar chart
st.subheader("Dimension profile")
dims = list(sc.DIMENSIONS.keys())
values = [dimension_scores[d] for d in dims]
radar = go.Figure()
radar.add_trace(
    go.Scatterpolar(
        r=values + [values[0]],
        theta=dims + [dims[0]],
        fill="toself",
        name="Score",
        line=dict(color=rec.color),
    )
)
radar.update_layout(
    polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
    showlegend=False,
    height=460,
    margin=dict(l=60, r=60, t=40, b=40),
)
st.plotly_chart(radar, width="stretch")

# Measured vs self-reported transparency
with st.expander("Which dimensions were measured vs. self-reported?", expanded=True):
    st.markdown(
        "Only Adoption and Cost Visibility can be computed from a CSV. Governance, "
        "Risk & Compliance, Executive Ownership, Workflow Integration, Value Tracking, "
        "and Data Readiness are inherently organizational judgment calls."
    )
    for d in dims:
        flag = measured_flags[d]
        tag = "📈 measured from data" if flag == "measured" else "📝 self-reported"
        st.markdown(f"- **{d}** — {dimension_scores[d]:.0f}/100 · {tag}")

# Lowest dimensions + actions
st.subheader("Top 3 gaps to close before scaling")
for name, score, action in sc.lowest_dimensions(dimension_scores, 3):
    with st.container(border=True):
        st.markdown(f"**{name} — {score:.0f}/100**")
        st.markdown(action)

# Cost trend chart if available
if cost_from_csv is not None:
    st.subheader("Cost per unit trend (from your data)")
    trend = cost_from_csv["trend"]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=trend["date"], y=trend["cost_per_unit"], mode="lines+markers")
    )
    fig.update_layout(
        yaxis_title=f"Cost per {cost_from_csv['usage_col'][:-1] if cost_from_csv['usage_col'].endswith('s') else cost_from_csv['usage_col']}",
        xaxis_title="Date",
        height=340,
        margin=dict(l=40, r=40, t=20, b=40),
    )
    st.plotly_chart(fig, width="stretch")

st.divider()
st.caption(
    "Positioning tool for pilot-to-scale decisions. Scores reflect the inputs provided; "
    "gates encode that governance and risk failures block scaling regardless of value."
)
