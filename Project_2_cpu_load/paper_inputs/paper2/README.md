# Paper 2

Paper: `Load Balancing in Cloud Computing Using Dynamic Load Management Algorithm`

Implementation file:

- `paper_algorithms/paper2.py`

## What This Algorithm Does

This paper uses a VM load balancer that:

- keeps a VM status table
- checks which VMs are `BUSY` or `AVAILABLE`
- counts active load on VMs
- assigns the request to the least loaded available VM
- queues requests if no VM is currently available

## Main Inputs

- `tasks`
- `task arrival time`
- `task length`
- `VM list`
- `VM status`
- `VM active load count`
- `request queue`

## Important Notes

- This paper is more focused on `response time`.
- The algorithm is close to a dynamic least-loaded VM assignment method.
- If all VMs are busy, requests wait in queue.

## Run

```powershell
python run_paper_algorithm.py --paper paper2 --preview
```
