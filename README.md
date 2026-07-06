# AI Pilot-to-Scale Value Scorecard

A per-initiative **decision gate** for a specific, already-piloted AI initiative:
should it **scale**, be **redesigned**, or **stay in pilot**?

## Why this exists

The market is saturated with generic "AI readiness" surveys that assess an
organization in the abstract. That is not the hard decision leaders actually face.
The hard decision is *per initiative*: this pilot ran — do we now put scale-level
budget and risk behind it, send it back for redesign, or keep it contained?

That decision is where most enterprise AI value leaks out:

- **RAND (2025):** only 19.7% of enterprise AI initiatives fully deliver on their business case.
- **Deloitte State of AI in the Enterprise (2026):** organizations scale fewer than 30% of the pilots they run.
- **MIT NANDA (2025):** 95% of enterprise generative AI pilots show no measurable P&L impact.
- **Gartner (April 2026):** only 28% of AI use cases meet ROI expectations; 85% of failures tie back to poor data quality.
- **KPMG (2026):** token/usage-based AI pricing is making cost harder to track; clearer cost visibility correlates with more reliable ROI measurement.

This tool encodes that reality into a scored gate rather than a vibe check. These
statistics are cited inside the app itself, not just here.

## Scoring methodology (exact)

**8 dimensions, 3 diagnostic statements each (24 total), rated 1-5 (Likert).**

Each dimension's 1-5 average is mapped to a 0-100 score:

```
dimension_score = (average_likert - 1) / 4 * 100
```

**Six weighted (value) dimensions** — these sum to the weighted readiness score:

| Dimension              | Weight |
|------------------------|--------|
| Executive Ownership    | 20%    |
| Value Tracking         | 18%    |
| Data Readiness         | 17%    |
| Adoption               | 15%    |
| Workflow Integration   | 15%    |
| Cost Visibility        | 15%    |
| **Total**              | **100%** |

```
weighted_readiness_score = Σ (dimension_score × weight)   # 6 non-gate dimensions only
```

**Two gate dimensions** (Governance, Risk & Compliance) — scored 0-100 but **not**
part of the weighted total. They act as independent safety gates.

## Gate logic (exact)

Gates are evaluated on each gate dimension's 0-100 score:

1. **Hard fail:** if *either* gate dimension scores **below 20** → recommendation is
   forced to **Hold in Pilot**, regardless of the weighted score. This short-circuits
   everything else.
2. **Soft fail:** else if *either* gate dimension scores **below 45** → the
   recommendation is **capped at Needs Redesign**, even if the weighted score alone
   would justify Scale.
3. **Otherwise:** the recommendation follows the weighted score band:
   - **≥ 75** → Ready to Scale
   - **50-74** → Needs Redesign Before Scaling
   - **< 50** → Hold in Pilot

Boundaries use strict `<` for failures, so a gate at **exactly 45.0 is a pass** and a
weighted score of **exactly 75.0 is Scale**. (Both boundary cases are covered by the
test suite.)

After scoring, the app surfaces the **three lowest-scoring dimensions** with specific
next actions tied to what a low score on that dimension operationally implies.

## Hybrid input: what's automatable vs. what requires human judgment

A deliberate design point — and part of the pitch — is that **most of this cannot be
computed from a spreadsheet.** Governance, Risk & Compliance, Executive Ownership,
Workflow Integration, Value Tracking, and Data Readiness are organizational judgment
calls. No CSV tells you whether a single named leader is truly accountable, or whether
a regulator would accept your risk assessment. Those are honestly self-reported.

**Two dimensions genuinely can be measured from data**, and the app lets you upload a
CSV to replace the sliders for them:

- **Adoption** — upload a usage log (`date`, `user_id`, `interactions`). The score is
  computed from active-user coverage (mean vs. peak daily active users), consistency
  (share of days with activity), and engagement frequency (interactions per active
  user per active day). Falls back to sliders if no file is uploaded.
- **Cost Visibility** — upload a cost log (`date`, `cost`, and `interactions` **or**
  `tokens`). The score reflects whether cost is even trackable at per-unit granularity,
  the completeness of that data, and the stability of cost-per-unit over time. It also
  renders a cost-per-unit trend. Falls back to sliders if no file is uploaded.

The results screen labels every dimension explicitly as **📈 measured from data** or
**📝 self-reported**, so the provenance of each score is transparent.

Two synthetic sample CSVs (`sample_usage_log.csv`, `sample_cost_log.csv`) are included
so the tool can be demoed immediately without real company data.

## Tech stack

- **Streamlit** — UI
- **Plotly** — radar chart + cost trend
- **pandas** — CSV parsing and scoring
- **scoring_config.py** — question bank + all scoring/gate logic (no Streamlit imports,
  so it is unit-testable in isolation)
- **app.py** — orchestration/UI only

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then, optionally, upload `sample_usage_log.csv` and `sample_cost_log.csv` on the
Adoption and Cost Visibility panels to see the data-driven path.

## Tests

```bash
python test_scoring.py   # gate thresholds, boundaries, weights, weighted bands
python test_csv.py       # CSV scoring + graceful error handling
```

## Files

```
app.py                  Streamlit UI (orchestration only)
scoring_config.py       Questions, weights, scoring + gate logic, CSV scoring
generate_samples.py     Regenerates the two sample CSVs
sample_usage_log.csv    Synthetic adoption/usage data (demo)
sample_cost_log.csv     Synthetic cost/usage data (demo)
test_scoring.py         Scoring/gate unit tests
test_csv.py             CSV path + error-handling tests
requirements.txt
```
