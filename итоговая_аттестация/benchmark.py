"""Измерение локального расчёта без сети и отрисовки страницы."""
from statistics import median
from time import perf_counter
import joblib
import pandas as pd
from selection_model import ROOT
from train import FEATURES, load_data, partition


def measure():
    file = ROOT / "results/model.joblib"
    model = joblib.load(file)
    data = partition(load_data(ROOT / "data/priznaki.csv"))["test"][FEATURES]
    model.predict_proba(data)
    times = []
    for _ in range(100):
        start = perf_counter()
        model.predict_proba(data)
        times.append(1000 * (perf_counter() - start))
    return {"bytes": file.stat().st_size, "rows": len(data), "runs": len(times),
            "median_ms": round(median(times), 2), "p95_ms": round(float(pd.Series(times).quantile(.95)), 2)}


if __name__ == "__main__":
    print(measure())
