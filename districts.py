import csv
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).parent / "references/nfhs5-malnutrition/datafile.csv"
METRICS = {77:"Stunting · under 5",78:"Wasting · under 5",80:"Underweight · under 5",
           19:"Women 15–49 · 10+ years of school",18:"Women 15–49 · literate",
           12:"Population · improved drinking water",13:"Population · improved sanitation"}


def percent(raw):
    try:
        v = float(raw.strip())
        return v if 0<=v<=100 else None
    except ValueError:
        return None


@lru_cache(maxsize=1)
def districts():
    with FILE.open(encoding="utf-8-sig",newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if not all(word in header[i].lower() for i,word in zip(METRICS,
                    ["stunted","wasted","underweight","school","literate","water","sanitation"])):
            raise ValueError("Unexpected district columns")
        return sorted([(f"{r[1].strip()} · {r[0].strip()}",[percent(r[i]) for i in METRICS])
                       for r in reader],key=lambda r:r[0])



@lru_cache(maxsize=1)
def states():
    """Unweighted medians across reporting districts, never state prevalence."""
    from statistics import median
    grouped = {}
    for district,values in districts():
        state = district.split(" · ")[0]
        grouped.setdefault(state,[]).append(values)
    def summary(values):
        valid = [v for v in values if v is not None]
        return round(median(valid),1) if valid else None
    return [(f"{state} ({len(rows)} districts)",[summary(items) for items in zip(*rows)])
            for state,rows in grouped.items()]
