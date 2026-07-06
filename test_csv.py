"""Test CSV scoring paths and graceful error handling."""
import io
import scoring_config as sc

print("=== Adoption from sample CSV ===")
with open("sample_usage_log.csv") as f:
    res = sc.score_adoption_from_csv(f)
print(f"  score={res['score']:.1f}")
for k, v in res["detail"].items():
    print(f"    {k}: {v}")
assert 0 <= res["score"] <= 100

print("\n=== Cost Visibility from sample CSV ===")
with open("sample_cost_log.csv") as f:
    res = sc.score_cost_visibility_from_csv(f)
print(f"  score={res['score']:.1f}  usage_col={res['usage_col']}")
for k, v in res["detail"].items():
    print(f"    {k}: {v}")
print(f"  trend rows: {len(res['trend'])}")
assert 0 <= res["score"] <= 100

print("\n=== Error handling ===")

def expect_error(fn, buf, label):
    try:
        fn(buf)
        print(f"  FAIL: {label} did not raise")
        raise SystemExit(1)
    except sc.CSVScoreError as e:
        print(f"  OK  {label}: {e}")

# empty file
expect_error(sc.score_adoption_from_csv, io.StringIO(""), "empty file")
# missing columns
expect_error(sc.score_adoption_from_csv,
             io.StringIO("date,foo\n2026-01-01,1\n"), "missing user_id/interactions")
# non-numeric interactions
expect_error(sc.score_adoption_from_csv,
             io.StringIO("date,user_id,interactions\n2026-01-01,u1,abc\n"),
             "all non-numeric interactions")
# cost CSV without usage column
expect_error(sc.score_cost_visibility_from_csv,
             io.StringIO("date,cost\n2026-01-01,5\n"), "cost CSV missing usage col")
# cost CSV with zero usage everywhere
expect_error(sc.score_cost_visibility_from_csv,
             io.StringIO("date,cost,interactions\n2026-01-01,5,0\n"),
             "cost CSV zero usage")

# tokens instead of interactions should work
res = sc.score_cost_visibility_from_csv(
    io.StringIO("date,cost,tokens\n2026-01-01,5,1000\n2026-01-02,6,1200\n"))
print(f"  OK  tokens-based cost CSV scored: {res['score']:.1f} (usage_col={res['usage_col']})")

print("\nAll CSV tests passed.")
