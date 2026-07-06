"""
scoring_config.py
Question bank, weights, and all scoring logic for the
AI Pilot-to-Scale Value Scorecard.

Kept free of Streamlit so the logic can be unit-tested in isolation.
"""

from __future__ import annotations
import io
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd


# ---------------------------------------------------------------------------
# Dimension definitions
# ---------------------------------------------------------------------------

# weight is None for GATE dimensions (they don't contribute to the weighted score).
DIMENSIONS: Dict[str, Dict] = {
    "Value Tracking": {
        "weight": 0.18,
        "gate": False,
        "measurable": False,
        "questions": [
            "We have defined a specific business KPI this initiative must move "
            "(e.g. cost per case, cycle time, error rate) - not just 'engagement' or 'usage.'",
            "We measure actual before/after performance against that KPI using real data, not anecdotes.",
            "We could state today, in one sentence, the dollar or hour value this initiative "
            "has delivered so far.",
        ],
    },
    "Adoption": {
        "weight": 0.15,
        "gate": False,
        "measurable": True,  # can be computed from a usage-log CSV
        "questions": [
            "Target users use this AI tool as part of their default workflow, not as an "
            "optional add-on they can ignore.",
            "We track adoption metrics (active users, frequency, task completion) and review "
            "them on a regular cadence.",
            "Change management (training, incentives, communication) was budgeted and executed, "
            "not left informal.",
        ],
    },
    "Governance": {
        "weight": None,
        "gate": True,
        "measurable": False,
        "questions": [
            "A single named owner is accountable for this initiative's standards, risk, and "
            "lifecycle - not a shared/diffuse responsibility.",
            "A governance body (steering committee, model risk function, etc.) signs off on "
            "changes and monitors performance on an ongoing basis.",
            "Escalation paths are defined: someone knows exactly who to call if the model "
            "misbehaves or drifts.",
        ],
    },
    "Data Readiness": {
        "weight": 0.17,
        "gate": False,
        "measurable": False,
        "questions": [
            "The data this initiative depends on in production matches what was used in the "
            "pilot - not a hand-cleaned subset.",
            "Data pipelines refresh and validate automatically, without someone manually "
            "re-assembling the dataset each time.",
            "Data lineage and access controls are documented well enough to survive an audit.",
        ],
    },
    "Workflow Integration": {
        "weight": 0.15,
        "gate": False,
        "measurable": False,
        "questions": [
            "This AI tool is embedded directly inside the system or process people already "
            "use - not a separate tab or manual step.",
            "The initiative was designed alongside the teams whose workflow it touches "
            "(ops, compliance, IT), not built in isolation.",
            "Handling exceptions, overrides, and edge cases is a defined part of the process, "
            "not improvised case by case.",
        ],
    },
    "Cost Visibility": {
        "weight": 0.15,
        "gate": False,
        "measurable": True,  # can be computed from a cost/usage CSV
        "questions": [
            "We track cost per unit of use (per inference, per case, per interaction) - not "
            "just a total monthly bill.",
            "We have modeled how cost changes as usage scales 10x, including exposure to "
            "usage-based or token pricing.",
            "Someone reviews AI spend against the value it is producing on a regular cadence.",
        ],
    },
    "Executive Ownership": {
        "weight": 0.20,
        "gate": False,
        "measurable": False,
        "questions": [
            "A named senior leader - not just the project team - is accountable for this "
            "initiative's business outcome.",
            "This initiative appears in a leadership-level roadmap or budget conversation, "
            "not just a departmental backlog.",
            "Leadership actively removes organizational blockers (budget, access, cross-team "
            "friction) when they arise.",
        ],
    },
    "Risk & Compliance": {
        "weight": None,
        "gate": True,
        "measurable": False,
        "questions": [
            "We have assessed and documented the risk if this system is wrong, biased, or "
            "produces an unexpected output in a live case.",
            "Human review or override exists for higher-stakes decisions the AI influences.",
            "This initiative has been checked against relevant regulatory/compliance "
            "requirements for our industry, not assumed to be fine.",
        ],
    },
}

GATE_DIMENSIONS = [name for name, d in DIMENSIONS.items() if d["gate"]]
WEIGHTED_DIMENSIONS = [name for name, d in DIMENSIONS.items() if not d["gate"]]
MEASURABLE_DIMENSIONS = [name for name, d in DIMENSIONS.items() if d["measurable"]]

# Gate thresholds
HARD_FAIL_THRESHOLD = 20.0   # below this on either gate -> forced Hold
SOFT_FAIL_THRESHOLD = 45.0   # below this on either gate -> capped at Redesign

# Weighted-score bands
SCALE_THRESHOLD = 75.0
REDESIGN_THRESHOLD = 50.0


# ---------------------------------------------------------------------------
# Research benchmarks (cited inside the app)
# ---------------------------------------------------------------------------

BENCHMARKS: List[Dict[str, str]] = [
    {
        "source": "RAND (2025)",
        "stat": "Only 19.7% of enterprise AI initiatives fully deliver on their business case.",
    },
    {
        "source": "Deloitte State of AI in the Enterprise (2026)",
        "stat": "Organizations scale fewer than 30% of the AI pilots they run.",
    },
    {
        "source": "MIT NANDA (2025)",
        "stat": "95% of enterprise generative AI pilots show no measurable P&L impact.",
    },
    {
        "source": "Gartner (April 2026)",
        "stat": "Only 28% of AI use cases meet ROI expectations; 85% of failures tie back to poor data quality.",
    },
    {
        "source": "KPMG (2026)",
        "stat": "Token/usage-based AI pricing is making cost harder to track; clearer cost "
                "visibility correlates with more reliable ROI measurement.",
    },
]


# ---------------------------------------------------------------------------
# Core scoring helpers
# ---------------------------------------------------------------------------

def likert_to_100(avg_likert: float) -> float:
    """Convert a 1-5 average onto a 0-100 scale."""
    return (avg_likert - 1.0) / 4.0 * 100.0


def dimension_score_from_likert(responses: List[float]) -> float:
    """Average a list of 1-5 responses and map to 0-100."""
    if not responses:
        raise ValueError("No responses provided for dimension.")
    avg = sum(responses) / len(responses)
    return likert_to_100(avg)


def validate_weights() -> None:
    """Guard: non-gate weights must sum to 1.0."""
    total = sum(DIMENSIONS[d]["weight"] for d in WEIGHTED_DIMENSIONS)
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"Non-gate weights sum to {total}, expected 1.0")


def weighted_readiness_score(dimension_scores: Dict[str, float]) -> float:
    """Weighted sum of the six non-gate dimensions (each already 0-100)."""
    validate_weights()
    return sum(
        dimension_scores[d] * DIMENSIONS[d]["weight"] for d in WEIGHTED_DIMENSIONS
    )


# ---------------------------------------------------------------------------
# Recommendation / gate logic
# ---------------------------------------------------------------------------

@dataclass
class Recommendation:
    label: str
    color: str
    summary: str
    weighted_score: float
    gate_status: Dict[str, str]  # dimension -> "pass" | "soft-fail" | "hard-fail"


REC_SCALE = "Ready to Scale"
REC_REDESIGN = "Needs Redesign Before Scaling"
REC_HOLD = "Hold in Pilot"

REC_COLORS = {
    REC_SCALE: "#1a7f4b",     # green
    REC_REDESIGN: "#c77700",  # amber
    REC_HOLD: "#b4232c",      # red
}

REC_SUMMARIES = {
    REC_SCALE: (
        "This initiative clears both governance gates and scores strongly on the "
        "weighted value dimensions. It is a credible candidate to move from pilot to "
        "scaled production, with continued monitoring of its weakest dimensions."
    ),
    REC_REDESIGN: (
        "This initiative is not yet a safe scale decision. Either its weighted value "
        "score is middling or a governance gate is only partially satisfied. Address the "
        "lowest-scoring dimensions below before committing scale-level budget."
    ),
    REC_HOLD: (
        "This initiative should stay in pilot. Either the weighted value case is too weak "
        "or a governance / risk gate has effectively failed. Scaling now would expose the "
        "organization to unmanaged risk or unproven value."
    ),
}


def _gate_status_for(score: float) -> str:
    if score < HARD_FAIL_THRESHOLD:
        return "hard-fail"
    if score < SOFT_FAIL_THRESHOLD:
        return "soft-fail"
    return "pass"


def recommend(dimension_scores: Dict[str, float]) -> Recommendation:
    """
    Apply gate logic then weighted-score bands.

    Gate logic:
      - Either gate < 20  -> forced Hold (hard fail, short-circuits everything).
      - Else either gate < 45 -> capped at Redesign even if weighted would say Scale.
      - Otherwise band on weighted score: >=75 Scale, 50-74 Redesign, <50 Hold.

    Boundary note: comparisons use strict < for fails, so a gate exactly at 45.0
    is a pass, and a weighted score exactly at 75.0 is Scale.
    """
    weighted = weighted_readiness_score(dimension_scores)

    gate_status = {g: _gate_status_for(dimension_scores[g]) for g in GATE_DIMENSIONS}

    any_hard_fail = any(s == "hard-fail" for s in gate_status.values())
    any_soft_fail = any(s == "soft-fail" for s in gate_status.values())

    if any_hard_fail:
        label = REC_HOLD
    else:
        # Base band from weighted score
        if weighted >= SCALE_THRESHOLD:
            band = REC_SCALE
        elif weighted >= REDESIGN_THRESHOLD:
            band = REC_REDESIGN
        else:
            band = REC_HOLD

        # Soft fail caps at Redesign (only matters if band would have been Scale)
        if any_soft_fail and band == REC_SCALE:
            band = REC_REDESIGN
        label = band

    return Recommendation(
        label=label,
        color=REC_COLORS[label],
        summary=REC_SUMMARIES[label],
        weighted_score=weighted,
        gate_status=gate_status,
    )


# ---------------------------------------------------------------------------
# Lowest-dimension next actions
# ---------------------------------------------------------------------------

NEXT_ACTIONS: Dict[str, str] = {
    "Value Tracking": (
        "Lock a single business KPI and instrument before/after measurement on real data. "
        "Until you can state the delivered dollar or hour value in one sentence, treat any "
        "ROI claim as unproven."
    ),
    "Adoption": (
        "Move the tool into the default workflow and stand up an active-user / frequency "
        "dashboard reviewed on a fixed cadence. Fund change management explicitly rather "
        "than assuming voluntary uptake."
    ),
    "Governance": (
        "Name one accountable owner and a standing sign-off body, and write down the "
        "escalation path for model drift or misbehavior. This is a gate: a weak score here "
        "blocks scaling regardless of value."
    ),
    "Data Readiness": (
        "Reconcile production data against the pilot dataset, automate refresh/validation, "
        "and document lineage and access controls to audit standard before adding load."
    ),
    "Workflow Integration": (
        "Embed the tool inside the system people already use and define how exceptions and "
        "overrides are handled. A separate tab or manual step will cap real adoption."
    ),
    "Cost Visibility": (
        "Instrument cost per interaction and model the 10x-usage curve, including token / "
        "usage-based pricing exposure, then review spend against value on a set cadence."
    ),
    "Executive Ownership": (
        "Assign a named senior leader accountable for the business outcome and get the "
        "initiative onto a leadership roadmap so blockers get cleared with real authority."
    ),
    "Risk & Compliance": (
        "Document failure-mode risk, add human review/override for high-stakes decisions, "
        "and validate against your industry's regulatory requirements. This is a gate: "
        "leaving it to assumption blocks scaling."
    ),
}


def lowest_dimensions(dimension_scores: Dict[str, float], n: int = 3) -> List[Tuple[str, float, str]]:
    """Return the n lowest-scoring dimensions with tailored next actions."""
    ordered = sorted(dimension_scores.items(), key=lambda kv: kv[1])
    return [(name, score, NEXT_ACTIONS[name]) for name, score in ordered[:n]]


# ---------------------------------------------------------------------------
# CSV-driven scoring (Adoption + Cost Visibility)
# ---------------------------------------------------------------------------

class CSVScoreError(Exception):
    """Raised with a user-friendly message when a CSV can't be scored."""


def _read_csv(file_or_buffer) -> pd.DataFrame:
    try:
        df = pd.read_csv(file_or_buffer)
    except pd.errors.EmptyDataError:
        raise CSVScoreError("The uploaded file is empty.")
    except Exception as e:  # malformed CSV, encoding issues, etc.
        raise CSVScoreError(f"Could not read the CSV: {e}")
    if df.empty:
        raise CSVScoreError("The CSV has no data rows.")
    return df


def _require_columns(df: pd.DataFrame, required: List[str], label: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise CSVScoreError(
            f"{label} CSV is missing required column(s): {', '.join(missing)}. "
            f"Found columns: {', '.join(map(str, df.columns))}."
        )


def score_adoption_from_csv(file_or_buffer) -> Dict:
    """
    Compute an Adoption score (0-100) from a usage log.

    Expected columns: date, user_id, interactions
    Signals combined:
      - active-user coverage: distinct active users vs. peak distinct users seen
      - engagement frequency: mean interactions per active user per active day,
        saturating around a target
      - consistency: fraction of days in the observed window that had any activity
    """
    df = _read_csv(file_or_buffer)
    _require_columns(df, ["date", "user_id", "interactions"], "Adoption / usage-log")

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["interactions"] = pd.to_numeric(df["interactions"], errors="coerce")
    df = df.dropna(subset=["date", "user_id", "interactions"])
    if df.empty:
        raise CSVScoreError(
            "No usable rows after parsing (check date and interactions are valid)."
        )
    df = df[df["interactions"] >= 0]
    if df.empty:
        raise CSVScoreError("All interaction values were negative or invalid.")

    total_days = (df["date"].max() - df["date"].min()).days + 1
    active_days = df["date"].dt.normalize().nunique()
    consistency = active_days / total_days if total_days > 0 else 0.0

    daily_active = df.groupby(df["date"].dt.normalize())["user_id"].nunique()
    mean_dau = daily_active.mean()
    peak_dau = daily_active.max()
    coverage = mean_dau / peak_dau if peak_dau > 0 else 0.0

    # frequency: interactions per active user per active day, target ~5 = full marks
    per_user_day = df.groupby([df["date"].dt.normalize(), "user_id"])["interactions"].sum()
    mean_freq = per_user_day.mean()
    freq_component = min(mean_freq / 5.0, 1.0)

    score = 100.0 * (0.4 * coverage + 0.3 * consistency + 0.3 * freq_component)
    score = max(0.0, min(100.0, score))

    return {
        "score": score,
        "detail": {
            "rows_used": int(len(df)),
            "window_days": int(total_days),
            "active_days": int(active_days),
            "mean_daily_active_users": round(float(mean_dau), 2),
            "peak_daily_active_users": int(peak_dau),
            "mean_interactions_per_user_day": round(float(mean_freq), 2),
            "coverage_component": round(float(coverage), 3),
            "consistency_component": round(float(consistency), 3),
            "frequency_component": round(float(freq_component), 3),
        },
    }


def score_cost_visibility_from_csv(file_or_buffer) -> Dict:
    """
    Compute a Cost Visibility score (0-100) from a cost/usage log.

    Expected columns: date, cost, and one of interactions|tokens
    The core idea: cost visibility maturity is largely about whether cost is even
    trackable at a per-unit granularity, and whether per-unit cost is stable/known.
      - granularity: do we have a usage denominator (interactions/tokens) at all?
      - completeness: fraction of rows with usable cost AND usage
      - stability: lower coefficient of variation of cost-per-unit -> more "known" cost
    Also returns a cost-per-interaction trend series for charting.
    """
    df = _read_csv(file_or_buffer)
    _require_columns(df, ["date", "cost"], "Cost Visibility")

    usage_col = None
    for candidate in ("interactions", "tokens"):
        if candidate in df.columns:
            usage_col = candidate
            break
    if usage_col is None:
        raise CSVScoreError(
            "Cost Visibility CSV needs a usage column named 'interactions' or 'tokens' "
            "so cost can be expressed per unit of use."
        )

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df[usage_col] = pd.to_numeric(df[usage_col], errors="coerce")

    total_rows = len(df)
    usable = df.dropna(subset=["date", "cost", usage_col])
    usable = usable[(usable[usage_col] > 0) & (usable["cost"] >= 0)]
    if usable.empty:
        raise CSVScoreError(
            "No usable rows with a valid date, cost, and positive usage were found."
        )

    completeness = len(usable) / total_rows if total_rows else 0.0

    usable = usable.sort_values("date")
    usable["cost_per_unit"] = usable["cost"] / usable[usage_col]

    cpu = usable["cost_per_unit"]
    mean_cpu = cpu.mean()
    std_cpu = cpu.std(ddof=0)
    cv = (std_cpu / mean_cpu) if mean_cpu > 0 else 1.0
    # stability: cv of 0 -> 1.0, cv of >=1 -> 0
    stability = max(0.0, 1.0 - min(cv, 1.0))

    # granularity always 1.0 here because a usage denominator exists;
    # completeness and stability drive the score.
    granularity = 1.0
    score = 100.0 * (0.4 * granularity + 0.3 * completeness + 0.3 * stability)
    score = max(0.0, min(100.0, score))

    trend = (
        usable.groupby(usable["date"].dt.normalize())["cost_per_unit"]
        .mean()
        .reset_index()
        .rename(columns={"date": "date", "cost_per_unit": "cost_per_unit"})
    )

    return {
        "score": score,
        "usage_col": usage_col,
        "trend": trend,
        "detail": {
            "rows_total": int(total_rows),
            "rows_used": int(len(usable)),
            "completeness_component": round(float(completeness), 3),
            "mean_cost_per_unit": round(float(mean_cpu), 6),
            "cost_per_unit_cv": round(float(cv), 3),
            "stability_component": round(float(stability), 3),
        },
    }
