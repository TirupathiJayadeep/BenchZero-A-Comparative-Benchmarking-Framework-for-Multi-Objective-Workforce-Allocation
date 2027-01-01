from pathlib import Path
import numpy as np
from benchzero.paretobench import Instance, WEIGHTS, solve, _save_archive

root = Path("results/final")
folder = root / "interruptions"
folder.mkdir(exist_ok=True)
model = Instance("L", 1002)
path = root / "MOEA-D_L_1002.npz"
if not (folder / path.name).exists():
    with np.load(path) as data:
        original = dict(data)
    assert original["seconds"] > 180
    updated = solve(model, "MOEA-D", model.budget)
    np.testing.assert_array_equal(updated["x"], original["x"])
    _save_archive(folder / path.name, **original)
    _save_archive(path, **updated)
    print("MOEA-D", original["seconds"], updated["seconds"])
path = root / "milp_L_1009.npz"
if not (folder / path.name).exists():
    with np.load(path) as data:
        original = dict(data)
    assert original["details"][3, 0] > 300
    model = Instance("L", 1009)
    x, details = model.exact(WEIGHTS[3:4], model.limit)
    assert len(x) == 1 and not model.evaluate(x)[1].any()
    _save_archive(folder / path.name, **original)
    original["x"][3] = x[0]
    original["values"][3] = model.evaluate(x)[0][0]
    original["details"][3] = details[0]
    _save_archive(path, **original)
    print("MILP", details)
