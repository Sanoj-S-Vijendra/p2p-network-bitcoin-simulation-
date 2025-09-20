# Design document 

**Purpose / High-level overview**

This document describes the design of `simulation.py`, a discrete-event Proof-of-Work (PoW) network simulator. It models peers with different network and CPU capabilities, transaction generation and gossip, mining, block propagation, orphan handling, and simple chain selection via a `BlockTree`.

---

# 1. Global state & conventions

- Global counters: `block_id`, `transaction_id`, `total_txns`, `coinbase_txns`.
- `block_id_map: dict[int, Block]` maps block id → `Block` object (code uses `-1` for genesis).
- Time units: **milliseconds** internally. CLI accepts seconds and the `Simulator` converts to ms.
- Each peer stores a mempool (`peer.mempool`) and an ID lookup (`peer.mempool_txn_id_map`).

---

# 2. High-level components

## `BlockTree`
- Stores blockchain structure by levels (`tree: list[dict[int,int]]`) and tracks forks/leaves.
- `id_level_map` maps block id → level index; `blocks` is the set of known block ids.
- `orphan_blocks` stores blocks whose parent is not yet known.

**Key methods:**
- `add_block(id, prev_blk_id)`: attaches a block (or stores it as orphan) and attempts orphan resolution.
- `get_longest_chain_leaves() -> list[int]`: returns current deepest-level block ids (leaves).
- `get_active_blocks() -> int`: returns number of blocks reachable from leaves (used for stale calculations).

Notes: `tree` stores levels explicitly to represent forks. Orphan resolution loops over `orphan_blocks` to attach newly satisfiable orphans.

## `Peer`
- Represents a node: `id`, `speed_type` ("fast"/"slow"), `cpu_type` ("high CPU"/"low CPU"), `gen` (peer-specific genesis `Block`), a `BlockTree` (`tree`), `prev_blk` (the block being mined on), `mempool` and `mempool_txn_id_map`.
- `__repr__` implemented for readable logging.

## `transactions` (data class)
- Lightweight transaction object with global `id`, `id_x` (sender `Peer` or special `-1` for coinbase), `id_y` (receiver), `amount`, and `timestamp`.

> Note: naming convention in code uses lowercase class name `transactions`. Consider renaming to `Transaction`.

## `Block`
- Fields: `id`, `prev_blk_id`, `timestamp` (ms), `txns` (list of transactions), `size` (KB), `balance` (dict peer id → balance after applying block).
- `get_miner_id()` scans txns to find the miner via the coinbase (transaction with `id_x.id == -1`).

## `Blockchain` (wrapper)
- Holds `peers: list[Peer]`, provides `get_peer(id)` and `create_topology()` to randomly connect peers (3–6 neighbors each).
- `total_hash_power()` aggregates hash power (high CPU peers count as 10, others as 1).

## `Simulator`
- Discrete-event engine with `current_time` (ms), `max_sim_time` (ms), `event_queue` (heap of `(timestamp, counter, event_type, data)`), and `event_counter` for tie-breaking.
- Handles scheduling and dispatching events: transaction generation and reception, block mining start and finish, and block reception.

**Main handlers:**
- `handle_generate_transaction`
- `handle_receive_transaction`
- `handle_start_mining`
- `handle_finish_mining`
- `handle_receive_block`

**Event scheduling**: `schedule_event(delay, event_type, data)` pushes `current_time + delay` onto the heap.

---

# 3. Core behaviours & data flow

1. **Transaction generation:** peers periodically create transactions (exponential inter-arrival with mean `T`), add to local mempool, and forward them to neighbors with latency determined by `latency()` function.
2. **Gossip:** receiving peers add txns (if unknown) and forward to their neighbors.
3. **Mining:** each peer schedules `START_MINING`, chooses a leaf to mine on (among longest-chain leaves), samples an exponential mining delay based on peer's hash power and mean block interval `I`, and schedules `FINISH_MINING`.
4. **Block creation:** miner includes coinbase + mempool transactions (subject to simplified balance checks), updates its `BlockTree`, removes included txns from mempool, and forwards the new block to neighbors with latency.
5. **Block reception:** peers accept blocks (validation mostly simplified/disabled), attach to their `BlockTree`, remove included txns from mempool, forward blocks, and may restart mining if the chain extended.

---

# 4. Supporting functions

## `create_blockchain(n, z0, z1)`
- Creates `n` peers and assigns `z0%` as slow links and `z1%` as low-CPU nodes.

## `latency(i: Peer, j: Peer, m: int) -> float` (ms)
- Models network transmission delay using bandwidth (100 Mbps for fast-fast links, otherwise 5 Mbps), an exponential component, random jitter, and serialized transmission time `(m*1000)/bandwidth`.

---

# 5. Command-line / entrypoint

CLI flags include `-n` (peers), `-z0` (percentage slow), `-z1` (percentage low-CPU), `-T` (mean txn time, seconds), `-I` (mean block time, seconds), and `-s` (simulation duration, seconds).

Example:
```bash
python simulation.py -n 20 -z0 20 -z1 30 -T 10 -I 10 -s 300
```
(Remember the script converts `T` and `I` from seconds to milliseconds internally.)

---
