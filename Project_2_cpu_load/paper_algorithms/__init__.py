from .paper1 import run_paper1_algorithm
from .paper2 import run_paper2_algorithm
from .paper4 import run_paper4_algorithm
from .paper5 import run_paper5_algorithm
from .paper6 import run_paper6_algorithm

PAPER_ALGORITHMS = {
    "paper1": run_paper1_algorithm,
    "paper2": run_paper2_algorithm,
    "paper4": run_paper4_algorithm,
    "paper5": run_paper5_algorithm,
    "paper6": run_paper6_algorithm,
}
