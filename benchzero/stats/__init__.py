"""Statistical analysis package for BenchZero.

See STATISTICAL_ANALYSIS.md for the full specification.
Modules:
- ranking: Fractional ranking with tie-breaking and invariant validation.
- friedman: Friedman test with tie correction and Iman-Davenport F.
- nemenyi: Nemenyi post-hoc test with pairwise p-values and CD groups.
- analysis: Full statistical analysis pipeline producing output files.
"""

from benchzero.stats.ranking import compute_ranks, validate_rank_invariants
from benchzero.stats.friedman import friedman_test
from benchzero.stats.nemenyi import nemenyi_test

__all__ = [
    "compute_ranks",
    "validate_rank_invariants",
    "friedman_test",
    "nemenyi_test",
]
