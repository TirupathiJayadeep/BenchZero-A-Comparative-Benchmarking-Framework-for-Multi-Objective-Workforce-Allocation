"""Build the revised manuscript from the single-worker experiment."""

import csv
import json
import statistics
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parent / "results" / "final"
TITLE = (
    "ParetoBench-WA: A Reproducible and Statistically Rigorous Benchmarking "
    "Framework for Multi-Objective Workforce Allocation across Exact, Heuristic, and Metaheuristic Solvers"
)


def read(name):
    with (ROOT / (name + ".csv")).open(encoding="utf8", newline="") as file:
        return list(csv.DictReader(file))


def mean(rows, field):
    return statistics.mean(float(r[field]) for r in rows)


def spread(rows, field):
    values = [float(row[field]) for row in rows if row[field]]
    return f"{statistics.mean(values):.3f} ± {statistics.stdev(values):.3f}"


def probability(p):
    return f"{float(p):.3g}"


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    section.left_margin = section.right_margin = Inches(0.92)
    section.top_margin = section.bottom_margin = Inches(0.85)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for level in (1, 2):
        style = doc.styles[f"Heading {level}"]
        style.font.name = "Times New Roman"
        style.font.size = Pt(14 if level == 1 else 12)
        style.font.color.rgb = RGBColor.from_string("173853")
        style.paragraph_format.space_before = Pt(9)
        style.paragraph_format.space_after = Pt(5)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("ParetoBench-WA     ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)

    def para(text, size=11, centre=False, bold=False):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.font.size = Pt(size)
        run.bold = bold
        if centre:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return p

    def heading(text):
        doc.add_heading(text, 2 if text[1:2] == "." else 1)

    def equation(number, text):
        p = para(f"{text}     ({number})", centre=True)
        p.runs[0].font.name = "Cambria Math"

    def table(title, header, rows):
        cap = para(title, 10, bold=True)
        cap.paragraph_format.keep_with_next = True
        if title.startswith("Table 1."):
            cap.paragraph_format.page_break_before = True
        grid = doc.add_table(rows=0, cols=len(header))
        grid.alignment = WD_TABLE_ALIGNMENT.CENTER
        grid.style = "Table Grid"
        for i, fields in enumerate([header, *rows]):
            row = grid.add_row()
            props = row._tr.get_or_add_trPr()
            props.append(OxmlElement("w:cantSplit"))
            if i == 0:
                props.append(OxmlElement("w:tblHeader"))
            for cell, value in zip(row.cells, fields):
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.space_before = Pt(3)
                run = p.add_run(str(value))
                run.font.size = Pt(9)
                run.bold = i == 0
                if i == 0:
                    shade = OxmlElement("w:shd")
                    shade.set(qn("w:fill"), "DCE9F2")
                    cell._tc.get_or_add_tcPr().append(shade)
        doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def figure(number, caption):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(ROOT / f"figure{number}.png"), width=Inches(6.25))
        para(f"Fig. {number}. {caption}", 10, centre=True)

    protocol = json.loads((ROOT / "protocol.json").read_text())
    packages = protocol["packages"]
    metrics, time = read("metrics"), read("time_matched")
    pairs, ranks = read("pairwise"), read("ranks")
    stats = json.loads((ROOT / "friedman.json").read_text())
    scalar = read("milp_summary")
    scaling = read("table5")
    hybrid = read("hybrid")
    solvers = protocol["solvers"]
    assert protocol["workers"] == 1 and protocol["generator"] == "legacy"
    assert len(metrics) == 210 and len(time) == 24 and len(pairs) == 21
    assert len(read("milp_weights")) == 300 and len(hybrid) == 30

    def group(rows, solver, size=None):
        return [
            r for r in rows if r["solver"] == solver and (not size or r["size"] == size)
        ]

    def hv(solver, size):
        return mean(group(metrics, solver, size), "hv")

    def rank(solver):
        return float(next(r["rank"] for r in ranks if r["solver"] == solver))

    def pair(a, b):
        return next(r for r in pairs if {r["first"], r["second"]} == {a, b})

    def matched(solver):
        return mean(group(time, solver), "hv")

    def wins(solver):
        return sum(
            float(r["hv"])
            == max(
                float(q["hv"])
                for q in metrics
                if (q["size"], q["seed"]) == (r["size"], r["seed"])
            )
            for r in group(metrics, solver)
        )

    exact = "MILP-WS"
    best = min(solvers[-3:], key=rank)
    sa_nsga = pair("SA-MW", "NSGA-II")
    difference = (
        "detected a difference"
        if float(sa_nsga["holm_p"]) < 0.05
        else "found no significant difference"
    )
    hv_list = ", ".join(f"{hv(exact, size):.3f}" for size in "SML")
    gains = [float(r["hv"]) - float(r["hv_milp"]) for r in hybrid]
    combined = sum(g > 1e-10 for g in gains)
    para(TITLE, 17, True, True)
    names = doc.add_paragraph()
    names.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for index, author in enumerate(
        [
            "Ravi Kumar Tenali",
            "Anitha Potnuri",
            "Pochi Reddy Gari Pochi Reddy",
            "Tirupathi Jayadeep",
            "Paida Ram Sai",
        ],
        1,
    ):
        if index > 1:
            names.add_run(", ")
        names.add_run(str(index)).font.superscript = True
        names.add_run(author.replace(" ", "\u00a0"))
    para(
        "¹ Department of C.S.E. and ² Department of AI & DS, Assistant Professors, Saveetha Engineering College, Chennai 602105, India",
        10,
        True,
    )
    para(
        "³˒⁴˒⁵ Students, Department of AIML, Saveetha Engineering College, Chennai 602105, India",
        10,
        True,
    )
    para("Corresponding author Anitha Potnuri · annithaa.potnuri99@gmail.com", 10, True)
    para(
        "engineer.ravikumar@gmail.com · pochireddy427@gmail.com · tirupathijayadeep@gmail.com · ramsaipyda@gmail.com",
        9,
        True,
    )
    heading("Abstract")
    para(
        "Assigning skilled workers to tasks requires a balance between labour cost, maximum workload and skill mismatch. ParetoBench-WA compares seven solvers on 30 synthetic instances with a common evaluator and a pooled reference front. We measure hypervolume (HV), inverted generational distance plus (IGD+) and contribution ratio. "
        f"The time-limited weighted-sum mixed-integer linear programme (MILP-WS) achieved the highest HV on {wins(exact)} of 30 instances. Mean HV was {hv_list} for small, medium and large instances, respectively. "
        f"Among the metaheuristics, {best.replace('MOEA-D', 'MOEA/D')} had the best mean rank ({rank(best):.2f}). Holm-adjusted Wilcoxon tests {difference} between simulated annealing and NSGA-II. "
        f"In four large instances with time-calibrated budgets, simulated annealing and MOEA/D achieved mean HV of {matched('SA-MW'):.3f} and {matched('MOEA-D'):.3f}, respectively. Combining MILP-WS and MOEA/D increased HV on {combined} of 30 instances. We provide the generator, solver code, archives and statistical analysis."
    )
    para(
        "Keywords   Workforce allocation, multi-objective optimisation, benchmarking, Pareto front, hypervolume, metaheuristics, mixed-integer programming",
        10,
    )
    background = (PAPER / "background.txt").read_text(encoding="utf8").splitlines()
    for line in background[:11]:
        if line[0].isdigit():
            heading(line)
        else:
            para(line)
    table(
        "Table 1. Scope of representative benchmarking resources.",
        [
            "Resource",
            "Primary scope",
            "Workforce model",
            "MILP baseline",
            "Indicators and tests",
        ],
        [
            ["pymoo [8]", "MOEA toolbox", "No", "No", "Indicators"],
            ["PlatEMO [9]", "MOEA platform", "No", "No", "Experiment tools"],
            ["COCO [10]", "Black-box optimisation", "No", "No", "Post-processing"],
            [
                "Surveys [1, 2]",
                "Literature synthesis",
                "Reviewed",
                "Reviewed",
                "Survey",
            ],
            [
                "ParetoBench-WA",
                "Workforce allocation",
                "Yes",
                "Yes",
                "Pooled fronts and tests",
            ],
        ],
    )
    heading("3  Problem Formulation")
    para(
        "Let W and T denote n workers and m tasks. Task j requires dⱼ hours and a skill vector rⱼ in [0,1]ᴷ. Worker i has wage wᵢ, skill vector qᵢ and capacity Hᵢ hours. The binary variable xᵢⱼ assigns task j to worker i. The skill match is one when the worker meets every requirement."
    )
    equation(1, "sᵢⱼ = 1 − Σₖ max(0, rⱼₖ − qᵢₖ) / Σₖ rⱼₖ")
    equation(2, "min  F(x) = (f₁(x), f₂(x), f₃(x))   over x ∈ X")
    equation(3, "f₁(x) = Σᵢ Σⱼ wᵢ dⱼ xᵢⱼ")
    equation(4, "f₂(x) = maxᵢ Σⱼ dⱼ xᵢⱼ")
    equation(5, "f₃(x) = Σᵢ Σⱼ dⱼ (1 − sᵢⱼ) xᵢⱼ")
    para(
        "Each task is assigned once and the workload of each worker is bounded by capacity. Total capacity must cover all task hours. This condition alone does not guarantee feasibility for indivisible tasks."
    )
    equation(6, "Σᵢ xᵢⱼ = 1   for every j")
    equation(7, "Σⱼ dⱼ xᵢⱼ ≤ Hᵢ   for every i,   xᵢⱼ ∈ {0, 1}")
    equation(8, "a ≺ b  ⇔  aₖ ≤ bₖ for every k and aₖ < bₖ for some k")
    para(
        "Proposition 1. Minimising makespan is NP-hard for two workers and strongly NP-hard when the number of workers is part of the input. Set all wages to one, skills to full coverage and each capacity to the total duration. Cost and skill gap are constant. The resulting identical-machine makespan problem admits reductions from PARTITION and 3-PARTITION, respectively."
    )
    para(
        "Proposition 2. Every exact minimiser of a strictly positive weighted sum is Pareto-optimal and supported. A dominating point would strictly reduce the weighted sum. A linear objective has the same minimum over the attainable set and its convex hull, so unsupported points cannot minimise it. A time-limited incumbent need not satisfy this guarantee."
    )
    para(
        "Lemma 1. Positive affine changes of units preserve the pooled normalised vectors when every objective has a positive range. For a component with minimum l and maximum u, the transformed ratio is (ay + b − al − b)/(au + b − al − b) = (y − l)/(u − l) for a > 0. Constant components are assigned zero on the reference front. Thus HV and IGD+ on the normalised front are invariant to these changes."
    )
    heading("4  Framework Architecture")
    para(
        "The six layers connect the instance generator, model, solver adapters, quality indicators, statistical analysis and archives. Each solver receives the same instance and its seed. The evaluator returns the three raw objectives and total excess hours. The archive contains feasible nondominated assignments and elapsed wall time."
    )
    figure(1, "The six layers of ParetoBench-WA.")
    para(
        "For each class, the generator uses NumPy default_rng with seeds 1001 through 1010. In order, it draws worker skills from Beta(2.5, 2), uniform requirements on [0, 1] and an independent mask with activation probability 0.5. One uniform draw is consumed on every instance and assigned to the first skill of each empty row. This rule fixes the random stream before drawing integer durations from 1 to 8 inclusive."
    )
    para(
        "Wages equal 20 plus 30 times mean skill plus independent Gaussian noise with standard deviation 2. Capacities are the ceilings of 1.35 times average task hours per worker multiplied by independent uniform factors on [0.8, 1.2]. If the sum is below 1.25 times total hours, the capacities are scaled to that threshold and rounded up."
    )
    para(
        "For cost and skill gap, lower bounds sum the best worker contribution for each task. The workload lower bound is the larger of the longest task and the mean workload. The generator draws 300 uniform assignments and takes the componentwise maxima for upper bounds. These search bounds are distinct from the pooled bounds used for evaluation."
    )
    figure(2, "The evaluation protocol for each instance.")
    para(
        "Algorithm 1. Generate one instance per class and seed. Run all seven methods, retain feasible nondominated vectors and pool their unique nondominated points. Normalise every archive with the pooled ideal and nadir. Calculate HV, IGD+, contribution, archive size and time. Compare the 30 complete blocks and repeat the large-instance time study on four seeds."
    )
    heading("5  Solvers")
    para(
        "The weighted methods use the ten triples of nonnegative integers summing to three. Divide each triple by three, add 0.02 to every component and divide by 1.06. The resulting positive weights sum to one."
    )
    equation(9, "f̃ₖ(x) = (fₖ(x) − lₖ) / (uₖ − lₖ)")
    para(
        "MILP-WS solves one linear assignment model per weight using HiGHS through scipy.optimize.milp [20]. The epigraph L bounds all worker loads. The solver uses a relative gap tolerance of 10⁻⁴ and retains the incumbent at the time limit. The implementation omits the constant objective offsets, so reported relative gaps refer to the unshifted linear objective."
    )
    equation(10, "min  λ₁ f̃₁(x) + λ₂ (L − l₂)/(u₂ − l₂) + λ₃ f̃₃(x)")
    equation(11, "Σⱼ dⱼ xᵢⱼ ≤ L   for every i")
    para(
        "Greedy-MW considers tasks in descending duration and assigns each to the feasible worker with the least weighted increase. LS-MW repeatedly accepts the first improving feasible reassignment from each greedy solution. Random Search samples workers independently and uniformly and retains feasible assignments."
    )
    para(
        "SA-MW uses a separate chain of B/10 proposals for each weight. Each move reassigns one task. The energy S is the weighted normalised score plus ρ times excess capacity hours v, where ρ is 20 divided by mean capacity. The temperature falls geometrically from 0.08 to 0.0001 over each chain. Accepted feasible assignments enter the archive."
    )
    equation(12, "P(accept) = min(1, exp(−ΔS/T))")
    para(
        "NSGA-II [6] uses constrained dominance, binary tournaments, crowding distance, uniform crossover with probability 0.9 and independent reassignment with probability 1.5/m per gene. Population sizes are 40, 60 and 80. Feasibility takes precedence over rank, and infeasible solutions are ordered by violation."
    )
    para(
        "MOEA/D [7] uses 45 weight triples at lattice step 1/8. It selects parents from eight neighbours with probability 0.9 and otherwise from the full population. Each child can replace up to two neighbours. The reference z* is the running feasible ideal. Variation follows NSGA-II. Initial assignments for all three metaheuristics use a capacity-aware random constructor."
    )
    equation(13, "g(x | λ, z*) = maxₖ λₖ |f̃ₖ(x) − z*ₖ| + ρ v(x)")
    table(
        "Table 2. Instance sizes and budgets. Each class has ten seeds and five skills.",
        [
            "Class",
            "Workers × tasks",
            "Binary variables",
            "Evaluations",
            "Seconds per weight",
            "Weights",
        ],
        [
            [s, f"{n} × {m}", n * m, f"{b:,}", t, len(protocol["weights"])]
            for s, (n, m, b, t, _) in protocol["classes"].items()
            if s != "XL"
        ],
    )
    heading("6  Evaluation Methodology")
    para(
        "Let Aₛ denote the feasible nondominated vectors of solver s. The pooled front R contains unique nondominated vectors. We use the ideal and nadir of R for min–max normalisation and a unit denominator for constant objectives. A point outside the hypervolume reference box contributes zero volume."
    )
    equation(14, "R = ND(⋃ₛ Aₛ)")
    equation(15, "HV(A) = volume(⋃ₐ∈A [a, r]),   r = (1.1, 1.1, 1.1)")
    equation(16, "IGD+(A, R) = meanᵣ∈R minₐ∈A ‖max(a − r, 0)‖₂")
    equation(17, "CR(A, R) = |A ∩ R| / |R|")
    para(
        "The exact three-dimensional HV calculation sweeps the third objective and accumulates two-dimensional areas [16]. Higher HV and lower IGD+ are preferable [17]. Shared reference points receive credit for each solver that found them. An empty archive has zero HV and contribution and undefined IGD+. We report the number of defined observations."
    )
    para(
        "The Friedman test uses average ranks with rank one best and a correction for ties [18,19]. Following rejection at 0.05, the Nemenyi diagram uses the studentised range critical value divided by √2. Two-sided paired Wilcoxon tests use Holm correction over all 21 pairs. Cliff’s delta compares every observation in one sample with every observation in the other."
    )
    equation(18, "χ² = 12N/[k(k + 1)] Σₛ (R̄ₛ − (k + 1)/2)²   before tie correction")
    equation(19, "CD = qα √(k(k + 1)/(6N))")
    equation(20, "p′₍ᵢ₎ = min(1, maxⱼ≤ᵢ (M − j + 1)p₍ⱼ₎)")
    equation(21, "δ = Pr(X > Y) − Pr(X < Y)")
    heading("7  Experimental Setup")
    para(
        f"All runs used a single worker on one machine with Python {protocol['python']}, NumPy {packages['numpy']}, SciPy {packages['scipy']}, HiGHS {protocol['highs']} and pymoo {packages['pymoo']}. HiGHS and numerical libraries were configured for one thread. The primary study used 30 instances, with one run per solver and seed. Random Search and the metaheuristics used the evaluation budgets in Table 2. SA-MW counts proposals and the evolutionary methods count initial populations and offspring. The heuristics and MILP use their own stopping rules."
    )
    para(
        "For four large instances, seeds 1001–1004, each metaheuristic starts with a budget scaled by the ratio of MILP time to its primary run time. The first five trials adjust the budget using the latest observed time, rounded to a multiple of ten. For any remaining misses, up to three further adjustments use the closest trial so far. We stop within 5% of the target or retain the closest trial by elapsed time alone. Calibration trials are logged separately. The scalability study uses three seeds per size and one equal-weight solve with a 12-second limit."
    )
    if (ROOT / "interruptions").is_dir():
        para(
            "Two measurements were interrupted during the run. We repeated MOEA/D on large seed 1002 and the fourth MILP weight on large seed 1009. The repeated MOEA/D archive contained the same assignments. The original records are retained separately and excluded from the statistics."
        )
    heading("8  Results and Discussion")
    heading("8.1  Hypervolume, IGD+ and Contribution")
    table(
        "Table 3. Mean normalised hypervolume ± sample standard deviation across ten instances per class.",
        ["Solver", "S (10 × 30)", "M (20 × 80)", "L (30 × 150)"],
        [[s, *[spread(group(metrics, s, c), "hv") for c in "SML"]] for s in solvers],
    )
    para(
        f"MILP-WS achieved the highest HV on {wins(exact)} instances. Its average archive contained {mean(group(metrics, exact), 'points'):.1f} points. Among the metaheuristics, {best} had the best overall mean rank. Random Search returned a mean of {mean(group(metrics, 'Random Search', 'L'), 'points'):.1f} feasible nondominated points on large instances."
    )
    figure(3, "Distribution of normalised hypervolume by instance class.")

    def indicator(s, c):
        observations = [r for r in group(metrics, s, c) if r["igd_plus"]]
        return (
            f"{mean(observations, 'igd_plus'):.3f} ({len(observations)})"
            if observations
            else "— (0)"
        )

    table(
        "Table 4. Mean IGD+ with the number of defined observations in parentheses, and mean contribution ratio.",
        ["Solver", "IGD+ S", "IGD+ M", "IGD+ L", "CR S", "CR M", "CR L"],
        [
            [
                s,
                *[indicator(s, c) for c in "SML"],
                *[f"{mean(group(metrics, s, c), 'cr'):.3f}" for c in "SML"],
            ]
            for s in solvers
        ],
    )
    for c in "SML":
        m = mean(group(metrics, exact, c), "igd_plus")
        d = mean(group(metrics, "MOEA-D", c), "igd_plus")
        para(
            f"Class {c} had mean IGD+ of {m:.3f} for MILP-WS and {d:.3f} for MOEA/D. The lower value favoured {'MILP-WS' if m < d else 'MOEA/D'}. MOEA/D contributed {mean(group(metrics, 'MOEA-D', c), 'cr'):.1%} of the pooled front."
        )
    para(
        "HV rewards coverage of the reference box. IGD+ measures distance to individual points on the pooled front. A dense archive can therefore have smaller IGD+ even when a sparse archive covers more volume."
    )
    figure(
        4,
        "Pairwise objective projections for medium seed 1003. Stars show the MILP-WS archive.",
    )
    figure(
        5,
        "Mean archive hypervolume at ten evaluation checkpoints. Shading shows one sample standard deviation. The dashed line shows final mean MILP-WS hypervolume.",
    )
    heading("8.2  Runtime and Scalability")
    for row in scalar:
        para(
            f"Class {row['size']} had {row['met_tolerance']} of {row['weights']} weighted solves meeting the stopping tolerance, including {row['zero_gap']} with a reported zero gap. The mean gap was {float(row['mean_gap_percent']):.3f}% and the maximum was {float(row['max_gap_percent']):.3f}%. Average MILP time per instance was {float(row['seconds']) / 10:.2f} seconds."
        )
    para(
        "The tolerance count includes nonzero gaps. A reported zero gap is evidence of a closed bound to numerical precision. Solver time limits are checked during optimisation and wall-clock return times can exceed the configured limit."
    )
    table(
        "Table 5. Equal-weight scalability study. Counts refer to three seeds per size. Scalar values are means.",
        [
            "Size",
            "Time (s)",
            "Tolerance met",
            "Zero gap",
            "Gap (%)",
            "MILP",
            "Greedy",
            "LS",
        ],
        [
            [
                f"{protocol['classes'][r['size']][0]} × {protocol['classes'][r['size']][1]}",
                f"{float(r['seconds']):.2f}",
                r["tolerance_met"],
                r["zero_gap"],
                f"{float(r['gap_percent']):.3f}",
                *[f"{float(r[k]):.3f}" for k in ("milp", "greedy", "local")],
            ]
            for r in scaling
        ],
    )
    xl = scaling[-1]

    def improvement(key):
        return 1 - float(xl["milp"]) / float(xl[key])

    para(
        f"At 40 × 250, the mean gap was {float(xl['gap_percent']):.3f}%. Relative to the mean scalar value of each heuristic, the MILP value was {abs(improvement('greedy')):.1%} {'lower' if improvement('greedy') >= 0 else 'higher'} than Greedy-MW and {abs(improvement('local')):.1%} {'lower' if improvement('local') >= 0 else 'higher'} than LS-MW. These are comparisons of three equal-weight runs, separate from the ten-weight HV study."
    )
    figure(
        6,
        "Mean runtime by solver and size on a logarithmic scale, and equal-weight MILP runtime with counts meeting tolerance.",
    )
    heading("8.3  Statistical Analysis")
    para(
        f"The tie-corrected Friedman test on 30 complete blocks gave χ²({stats['df']}) = {stats['chi2']:.2f}, p {stats['p'] if isinstance(stats['p'], str) else '= ' + probability(stats['p'])}. Mean ranks were "
        + ", ".join(f"{row['solver']} {float(row['rank']):.2f}" for row in ranks)
        + f". The Nemenyi critical difference was {stats['critical_difference']:.3f}."
    )
    figure(
        7,
        "Nemenyi diagram. Horizontal bars connect groups whose rank span is within the critical difference.",
    )
    table(
        "Table 6. All two-sided Wilcoxon comparisons of HV. Cliff’s delta is signed for the first solver relative to the second.",
        ["First solver", "Second solver", "Raw p", "Holm p", "Cliff’s δ"],
        [
            [
                r["first"],
                r["second"],
                probability(r["p"]),
                probability(r["holm_p"]),
                f"{float(r['cliff_delta']):.3f}",
            ]
            for r in pairs
        ],
    )
    smallest = min(float(r["p"]) for r in pairs)
    example = min(
        (r for r in pairs if float(r["p"]) == smallest),
        key=lambda r: abs(float(r["cliff_delta"])),
    )
    para(
        f"The smallest observed raw p-value was {probability(smallest)}. For {example['first']} versus {example['second']}, that p-value accompanied δ = {float(example['cliff_delta']):.3f}. The signed-rank test uses paired differences within each instance. Cliff’s delta compares all cross-sample pairs, so even a consistent paired advantage can coexist with overlapping marginal distributions."
    )
    para(
        f"The SA-MW and NSGA-II comparison gave a Holm-adjusted p-value of {probability(sa_nsga['holm_p'])}. The test {difference} at the 0.05 level. A nonsignificant result does not establish equivalence."
    )
    heading("8.4  Time-Matched Comparison and Hybrid Use")
    table(
        "Table 7. Four large instances with calibrated evaluation budgets. Entries are means ± sample standard deviations.",
        ["Solver", "HV", "IGD+", "Time (s)"],
        [
            [s, *[spread(group(time, s), k) for k in ("hv", "igd_plus", "seconds")]]
            for s in solvers[1:]
        ],
    )
    times = [r for r in time if r["solver"] in solvers[-3:]]
    misses = sum(abs(float(r["time_ratio"]) - 1) > 0.05 for r in times)
    errors = [abs(float(r["time_ratio"]) - 1) for r in times]
    para(
        f"The mean MILP-WS duration was {mean(group(time, exact), 'seconds'):.2f} seconds. The three metaheuristics averaged "
        + ", ".join(
            f"{mean(group(time, s), 'seconds'):.2f} seconds for {s}"
            for s in solvers[-3:]
        )
        + f". Of the twelve comparisons, {misses} fell outside the 5% target. The largest absolute timing deviation was {max(errors):.1%}."
    )
    leader = max(solvers[-3:], key=matched)
    para(
        f"Among the metaheuristics, {leader} had the highest mean HV ({matched(leader):.3f}) in the time study. The four observations support a descriptive comparison. Each time study uses its own pooled front, so its normalised scores depend on the solvers and budgets included."
    )
    figure(
        8,
        "Time-calibrated hypervolume and IGD+ on four large instances. Error bars show sample standard deviations.",
    )
    for size in "SML":
        block = [r for r in hybrid if r["size"] == size]
        para(
            f"In class {size}, combining the MILP-WS and MOEA/D archives raised mean HV from {mean(block, 'hv_milp'):.3f} to {mean(block, 'hv'):.3f} on the same reference scale."
        )
    heading("8.5  Practical Guidelines")
    para(
        f"For this workload, MILP-WS is a strong choice when coverage of the objective space is the priority. A decision maker who wants a dense set of alternatives can also inspect the MOEA/D archive. Combining the two improved HV on {combined} of 30 instances. The additional search time belongs to both solvers, while the merge itself requires only a nondominance check."
    )
    heading("9  Threats to Validity and Limitations")
    para(
        "Solver time depends on hardware, library versions and competing processes. HiGHS runs compiled code while the metaheuristics use Python and NumPy. Time-limited incumbents may change on another machine. The archived assignments support exact rescoring even when a fresh run produces different incumbents."
    )
    para(
        "The pooled reference depends on the participating solvers. A different pool can change the normalisation and the distances. The synthetic model omits shifts, precedence, time windows and long-term fairness. One run per solver and seed leaves within-instance variability unmeasured. Four time-calibrated instances provide limited evidence for generalising the timing results."
    )
    para(
        "The original supplementary generator and raw archives were unavailable. We report results for the documented generator in Section 4 and the same numerical library versions named in the original manuscript. The experiments evaluate protocol reproducibility on the implemented instances."
    )
    heading("10  Conclusion")
    para(
        f"ParetoBench-WA compares seven methods under a common evaluator and statistical protocol. MILP-WS achieved the highest hypervolume on {wins(exact)} of 30 instances. Its large-instance mean was {hv(exact, 'L'):.3f}, with a mean reported solver gap of {float(scalar[2]['mean_gap_percent']):.3f}%. {best} led the metaheuristics by average rank. In the four-instance timing study, {leader} led the metaheuristics by mean HV. Combining the MILP-WS and MOEA/D fronts increased mean hypervolume by {statistics.mean(gains):.3f}."
    )
    para(
        "Future work could compare ε-constraint and criterion-space methods, extend the model to real rosters and examine repeated stochastic runs per instance."
    )
    para(
        "Data and code availability. The repository includes the generator, solver implementations, locked environment, raw assignments and scripts for analysis. The results/final directory contains the data for this manuscript. The primary seeds are 1001–1010 in each class."
    )
    heading("References")
    for ref in background[12:]:
        p = para(ref, 10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.left_indent = Inches(0.23)
        p.paragraph_format.first_line_indent = Inches(-0.23)
    doc.core_properties.title = TITLE
    doc.core_properties.author = "Ravi Kumar Tenali, Anitha Potnuri, Pochi Reddy Gari Pochi Reddy, Tirupathi Jayadeep, Paida Ram Sai"
    doc.save(PAPER / "ParetoBench-WA.docx")


if __name__ == "__main__":
    build()
