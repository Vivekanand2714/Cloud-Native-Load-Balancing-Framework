# Paper 4

Paper: `Dynamic Method for Load Balancing in Cloud Computing`

Implementation file:

- `paper_algorithms/paper4.py`

## What This Algorithm Does

This paper uses counters at two levels:

- server node counter
- data center counter inside the selected node

For each request:

1. choose the node with minimum counter
2. inside that node, choose the data center with minimum counter
3. assign the request
4. increment counters
5. after completion, decrement counters

## Main Inputs

- `tasks`
- `server nodes`
- `data centers per node`
- `counter value per node`
- `counter value per data center`
- `VM processing speeds`

## Important Notes

- This is the clearest step-by-step algorithm among your papers.
- It is mainly focused on balanced request distribution and faster response.

## Run

```powershell
python run_paper_algorithm.py --paper paper4 --preview
```
