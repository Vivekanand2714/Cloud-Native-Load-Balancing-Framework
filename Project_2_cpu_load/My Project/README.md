# My Project

This folder now contains the project algorithm and a fair comparison runner.

Files:

- `project_algorithm.py`
- `compare_with_papers.py`
- `disaggregated_DLRM_trace.csv`

## Important Comparison Choice

The dataset is **not** used for the comparison run because the paper constraints vary.
To keep the comparison fair:

- all paper algorithms
- and the project algorithm

run on the same shared synthetic workload and the same VM setup.

The dataset stays useful for later project-specific evaluation and justification.

## Project Algorithm

The project algorithm is `AMRLB`:

- Adaptive Multi-Resource Load Balancing

It works in two stages:

1. Resource-aware initial assignment
2. Small rebalance pass from bottleneck VM to underloaded VM

Main idea:

- choose the VM with the best predicted completion score
- consider CPU, RAM, bandwidth, queue pressure, and VM speed
- improve final makespan using a safe migration pass

## Run

Run only the project algorithm:

```powershell
python "My Project\\project_algorithm.py"
```

Run the comparison against the remaining papers:

```powershell
python "My Project\\compare_with_papers.py"
```

## Output

The comparison script creates:

- `project_vs_papers_comparison.xlsx`
