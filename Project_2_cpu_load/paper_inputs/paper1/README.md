# Paper 1

Paper: `Dynamic load balancing algorithm for balancing the workload among virtual machine in cloud computing`

Implementation file:

- `paper_algorithms/paper1.py`

## What This Algorithm Does

This paper focuses on:

- sorting tasks by descending task length
- sorting VMs by descending processing speed
- assigning tasks initially
- detecting overloaded and underloaded VMs
- migrating tasks from overloaded VMs to underloaded VMs
- reducing `makespan`
- improving average resource utilization

## Main Inputs

- `tasks`
- `task length in MI`
- `task arrival time`
- `task bandwidth`
- `VM count`
- `VM MIPS`
- `VM bandwidth`
- `overload threshold = 80%`
- `underload threshold = 25%`

## Important Notes

- This paper is the most focused on `makespan` and `utilization`.
- Migration delay is included when a task is moved between VMs.
- In the code, the task and VM model is shared, but the scheduling logic is specific to this paper.

## Run

```powershell
python run_paper_algorithm.py --paper paper1 --preview
```
