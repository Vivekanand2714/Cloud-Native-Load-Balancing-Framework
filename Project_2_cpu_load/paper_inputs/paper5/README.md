# Paper 5

Paper: `A Dynamic Approach to Load Balancing in Cloud Infrastructure: Enhancing Energy Efficiency and Resource Utilization`

Implementation file:

- `paper_algorithms/paper5.py`

## What This Algorithm Does

This paper proposes `SBDLB`:

- checks whether a VM is above the allowed task threshold
- normalizes task length using min-max scaling
- checks available MIPS, RAM, and bandwidth
- if the VM cannot satisfy the task, score is `-1`
- otherwise:

`Score = availableMIPS + availableRAM + availableBW`

- the VM with highest score gets the task

## Main Inputs

- `tasks`
- `task length`
- `task arrival time`
- `VM MIPS`
- `VM RAM`
- `VM bandwidth`
- `max task threshold per VM`

## Important Notes

- This paper is more detailed than most of the others.
- It focuses on response time, processing time, cost, utilization, and energy-aware behavior.

## Run

```powershell
python run_paper_algorithm.py --paper paper5 --preview
```
