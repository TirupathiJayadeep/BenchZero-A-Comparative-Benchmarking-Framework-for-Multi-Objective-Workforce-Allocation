# Table 2: Benchmark Solver Portfolio

| Key | Solver | Family | Mechanism | Model Solved | Optimality Guarantee |
|---|---|---|---|---|---|
| `milp_eps` | MILP + ε-constraint | exact | Augmented ε-constraint method with 7×7 grid on linear MAD proxy | `milp_mad_proxy` | *optimal for model milp_mad_proxy only* |
| `cp_lex` | CP model | exact | Lexicographic constraint programming over 6 objective permutations | `cp_true_std_quantized` | *optimal for model cp_true_std_quantized only* |
| `greedy_cost` | Greedy-Cost | heuristic | Cost-minimizing greedy assignment with least-loaded tie breaking | `none` | *no optimality guarantee* |
| `list_balance` | List-Balance | heuristic | Longest-work-first priority list with least-loaded worker selection | `none` | *no optimality guarantee* |
| `nsga2` | NSGA-II | metaheuristic | Non-dominated sorting genetic algorithm II with feasibility-first domination | `none` | *no optimality guarantee* |
| `nsga3` | NSGA-III | metaheuristic | Reference-point based non-dominated sorting genetic algorithm III | `none` | *no optimality guarantee* |
| `moead` | MOEA/D | metaheuristic | Multi-objective evolutionary algorithm based on decomposition (Tchebycheff) | `none` | *no optimality guarantee* |
| `saga` | SA-GA | metaheuristic | Hybrid simulated annealing and genetic algorithm with Boltzmann acceptance | `none` | *no optimality guarantee* |