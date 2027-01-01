from pathlib import Path
import numpy as np
from benchzero.paretobench import Instance, solve, _save_archive

root = Path("results/final")
for seed in (1001, 1002):
    path = root / f"matched_NSGA-II_L_{seed}.npz"
    model = Instance("L", seed)
    target = np.load(root / f"milp_L_{seed}.npz")["details"][:, 0].sum()
    with np.load(path) as f:
        best = dict(f)
    history = best["calibration"].tolist()
    for _ in range(3):
        if abs(best["seconds"] / target - 1) <= 0.05:
            break
        count = (
            round(float(best["evaluations"]) * target / float(best["seconds"]) / 10)
            * 10
        )
        candidate = solve(model, "NSGA-II", count)
        history.append([count, candidate["seconds"]])
        if abs(candidate["seconds"] - target) < abs(best["seconds"] - target):
            best = candidate
        best["calibration"] = np.asarray(history)
        _save_archive(path, **best)
        print(seed, count, history[-1], float(best["seconds"]), flush=True)
