# Paper Implementation Notes

Each paper algorithm is implemented in its own file:

- `paper_algorithms/paper1.py`
- `paper_algorithms/paper2.py`
- `paper_algorithms/paper4.py`
- `paper_algorithms/paper5.py`
- `paper_algorithms/paper6.py`

Run one paper at a time:

```powershell
python run_paper_algorithm.py --paper paper1 --preview
python run_paper_algorithm.py --paper paper2 --preview
python run_paper_algorithm.py --paper paper4 --preview
python run_paper_algorithm.py --paper paper5 --preview
python run_paper_algorithm.py --paper paper6 --preview
```

## Exactness

These implementations are separated paper by paper, but they are not equally complete in the source papers.

- `paper4`: closest to exact because the paper provides a direct step sequence with node and data center counters.
- `paper2`: close to exact at the control-flow level because the paper gives numbered steps for the VM load balancer.
- `paper1`: close to exact at the policy level because the thresholds and migration rules are given, but some low-level scheduling details are still implicit.
- `paper5`: close to exact for the scoring formula because the score and min-max scaling are stated, though some runtime availability details are not fully specified.
- `paper6`: partially exact because the paper mixes pseudocode, queue theory, and equations, but does not fully specify every operational decision.

## Shared Model

To keep the implementations runnable in one workspace, they share:

- a common generated task format
- a common VM structure
- a common metric calculator

The allocation logic itself is kept separate per paper.
