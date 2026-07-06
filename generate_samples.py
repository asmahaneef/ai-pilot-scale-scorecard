"""Generate realistic synthetic sample CSVs for demoing the scorecard."""
import csv
import random
from datetime import date, timedelta

random.seed(42)

start = date(2026, 5, 1)

# ---- Usage log: date, user_id, interactions (45 days, ~12 users, growing adoption)
users = [f"u{i:03d}" for i in range(1, 13)]
with open("sample_usage_log.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "user_id", "interactions"])
    for day in range(45):
        d = start + timedelta(days=day)
        # adoption grows over the window
        active_fraction = min(0.4 + day * 0.012, 0.9)
        for u in users:
            if random.random() < active_fraction:
                inter = max(1, int(random.gauss(4 + day * 0.05, 2)))
                w.writerow([d.isoformat(), u, inter])

# ---- Cost log: date, cost, interactions, tokens (per-day aggregate, stable-ish cpu)
with open("sample_cost_log.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "cost", "interactions", "tokens"])
    for day in range(45):
        d = start + timedelta(days=day)
        interactions = max(10, int(random.gauss(60 + day * 1.5, 8)))
        tokens = interactions * int(random.gauss(1800, 150))
        # cost per interaction hovers ~$0.32 with mild noise
        cpu = random.gauss(0.32, 0.03)
        cost = round(interactions * cpu, 2)
        w.writerow([d.isoformat(), cost, interactions, tokens])

print("Wrote sample_usage_log.csv and sample_cost_log.csv")
