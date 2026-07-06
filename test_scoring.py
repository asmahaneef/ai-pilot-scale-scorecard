"""Vetting harness for scoring_config. Run directly: python test_scoring.py"""
import io
import scoring_config as sc


def all_dims_at(likert_value):
    """Return dimension_scores dict with every dimension's Likert mapped to 0-100."""
    return {d: sc.likert_to_100(likert_value) for d in sc.DIMENSIONS}


def dims_with(overrides_likert):
    """Base everything at Likert 5, override some dimensions by Likert value."""
    scores = {d: sc.likert_to_100(5) for d in sc.DIMENSIONS}
    for d, v in overrides_likert.items():
        scores[d] = sc.likert_to_100(v)
    return scores


print("=" * 70)
print("WEIGHTS")
total = sum(sc.DIMENSIONS[d]["weight"] for d in sc.WEIGHTED_DIMENSIONS)
print(f"  Non-gate weight sum = {total}  (expect 1.0)")
assert abs(total - 1.0) < 1e-9
print(f"  Weighted dims ({len(sc.WEIGHTED_DIMENSIONS)}): {sc.WEIGHTED_DIMENSIONS}")
print(f"  Gate dims ({len(sc.GATE_DIMENSIONS)}): {sc.GATE_DIMENSIONS}")
assert len(sc.WEIGHTED_DIMENSIONS) == 6
assert len(sc.GATE_DIMENSIONS) == 2
# every dimension has exactly 3 questions
for d, meta in sc.DIMENSIONS.items():
    assert len(meta["questions"]) == 3, d
print("  Every dimension has 3 questions. OK")

print("=" * 70)
print("CASE 1: all sliders = 5  (expect Ready to Scale)")
r = sc.recommend(all_dims_at(5))
print(f"  weighted={r.weighted_score:.1f}  label={r.label}  gates={r.gate_status}")
assert r.label == sc.REC_SCALE

print("=" * 70)
print("CASE 2: Governance sliders = 1, everything else = 5 (expect Hold, hard gate)")
r = sc.recommend(dims_with({"Governance": 1}))
print(f"  Governance score={sc.likert_to_100(1):.1f}  weighted={r.weighted_score:.1f}  "
      f"label={r.label}  gates={r.gate_status}")
assert r.label == sc.REC_HOLD
assert r.gate_status["Governance"] == "hard-fail"

print("=" * 70)
print("CASE 3: all sliders = 3  (expect Needs Redesign)")
r = sc.recommend(all_dims_at(3))
print(f"  each dim score={sc.likert_to_100(3):.1f}  weighted={r.weighted_score:.1f}  label={r.label}")
assert r.label == sc.REC_REDESIGN

print("=" * 70)
print("CASE 4: Governance exactly at 45 boundary, rest = 5 (expect Scale; boundary is >=)")
# find Likert giving exactly 45.0 -> (avg-1)/4*100 = 45 -> avg = 2.8
gov_scores = dims_with({})
gov_scores["Governance"] = 45.0   # set directly to the boundary
r = sc.recommend(gov_scores)
print(f"  Governance score=45.0  status={r.gate_status['Governance']}  "
      f"weighted={r.weighted_score:.1f}  label={r.label}")
assert r.gate_status["Governance"] == "pass", "45.0 must be a PASS (>=45), not soft-fail"
assert r.label == sc.REC_SCALE

print("=" * 70)
print("CASE 4b: Governance at 44.99 (just below boundary) -> soft-fail caps at Redesign")
gov_scores2 = dims_with({})
gov_scores2["Governance"] = 44.99
r = sc.recommend(gov_scores2)
print(f"  Governance score=44.99 status={r.gate_status['Governance']} label={r.label}")
assert r.gate_status["Governance"] == "soft-fail"
assert r.label == sc.REC_REDESIGN

print("=" * 70)
print("CASE 4c: Governance at exactly 20 -> pass hard gate, still soft-fail (Redesign)")
g3 = dims_with({}); g3["Governance"] = 20.0
r = sc.recommend(g3)
print(f"  score=20.0 status={r.gate_status['Governance']} label={r.label}")
assert r.gate_status["Governance"] == "soft-fail"  # 20 is not < 20
assert r.label == sc.REC_REDESIGN

print("=" * 70)
print("CASE 4d: Governance at 19.99 -> hard fail (Hold)")
g4 = dims_with({}); g4["Governance"] = 19.99
r = sc.recommend(g4)
print(f"  score=19.99 status={r.gate_status['Governance']} label={r.label}")
assert r.gate_status["Governance"] == "hard-fail"
assert r.label == sc.REC_HOLD

print("=" * 70)
print("CASE 5: weighted just below 75 boundary but gates pass -> Redesign")
# Set all weighted dims so weighted score = 74 exactly, gates pass at 100
s = {d: 100.0 for d in sc.GATE_DIMENSIONS}
for d in sc.WEIGHTED_DIMENSIONS:
    s[d] = 74.0
r = sc.recommend(s)
print(f"  weighted={r.weighted_score:.1f} label={r.label}")
assert abs(r.weighted_score - 74.0) < 1e-9
assert r.label == sc.REC_REDESIGN

print("  weighted = exactly 75 -> Scale")
for d in sc.WEIGHTED_DIMENSIONS:
    s[d] = 75.0
r = sc.recommend(s)
print(f"  weighted={r.weighted_score:.1f} label={r.label}")
assert r.label == sc.REC_SCALE

print("=" * 70)
print("LOWEST DIMENSIONS")
scores = dims_with({"Adoption": 1, "Cost Visibility": 2, "Data Readiness": 3})
low = sc.lowest_dimensions(scores, 3)
for name, score, action in low:
    print(f"  {name}: {score:.1f} -> {action[:60]}...")
assert low[0][0] == "Adoption"

print("\nAll scoring/gate assertions passed.")
