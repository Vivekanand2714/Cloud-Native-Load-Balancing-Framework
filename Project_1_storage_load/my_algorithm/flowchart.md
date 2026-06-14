# STAMP-VM Flowchart

```mermaid
flowchart TD
    A([Start]) --> B[Initialize VM storage nodes<br/>VM, CPU, Memory, Power, Storage, Time parameters]
    B --> C[Read incoming storage request<br/>size, CPU demand, memory demand,<br/>I/O intensity, deadline, TTL]
    C --> D{Any node available<br/>with free VM slot and storage?}
    D -- No --> E[Reject request]
    D -- Yes --> F[For each candidate node<br/>compute projected VM ratio]
    F --> G[Compute projected CPU, Memory,<br/>Power, and Storage utilization]
    G --> H[Estimate projected service time]
    H --> I[Compute temporal score]
    I --> J[Compute energy score]
    J --> K[Compute headroom score]
    K --> L[Compute stability score]
    L --> M[Compute final STAMP-VM score]
    M --> N[Select node with highest valid score]
    N --> O{Best score > 0?}
    O -- No --> E
    O -- Yes --> P[Place object on selected node]
    P --> Q[Update VM count, CPU, Memory,<br/>Power, Storage, placement history]
    Q --> R{More requests?}
    R -- Yes --> C
    R -- No --> S[Identify overloaded nodes<br/>using composite pressure threshold]
    S --> T{Any overloaded nodes?}
    T -- No --> Z([End])
    T -- Yes --> U[Rank stored objects by migration priority]
    U --> V[Evaluate target nodes using STAMP-VM score]
    V --> W{Migration gain > migration cost?}
    W -- No --> X[Keep object on source node]
    W -- Yes --> Y[Migrate object and update source/target states]
    X --> AA{More candidate objects?}
    Y --> AA
    AA -- Yes --> U
    AA -- No --> AB{More rebalance rounds?}
    AB -- Yes --> S
    AB -- No --> Z
```

## Step Sequence

1. Initialize all storage nodes with VM capacity, active VMs, CPU utilization, memory utilization, power utilization, storage capacity, used storage, bandwidth, and latency.
2. Receive a storage request with size, compute demand, memory demand, I/O intensity, deadline, and TTL.
3. Filter nodes that have enough storage and available VM capacity.
4. For each valid node, estimate the projected state after placing the request.
5. Compute:
   - Temporal score
   - Energy score
   - Headroom score
   - Stability score
6. Combine them into the final `STAMP-VM` score.
7. Select the node with the highest positive score.
8. If no positive-score node exists, reject the request.
9. After all requests are placed, detect overloaded nodes using the composite pressure score.
10. For each overloaded node, rank objects by migration priority.
11. Move an object only if migration benefit is greater than migration cost.
12. Repeat rebalance rounds until pressure is reduced or no useful migration remains.
13. Output final placement, utilization, pressure, and migration results.
