"""Graph algorithms (iterative)."""
from __future__ import annotations

import heapq


def topological_order(preds: dict[str, list[str]]) -> list[str]:
    """Kahn's algorithm with ties broken by id.

    Raises:
        ValueError: If the graph has a cycle.
    """
    succ: dict[str, list[str]] = {k: [] for k in preds}
    indeg = {k: len(v) for k, v in preds.items()}
    for k, ps in preds.items():
        for p in ps:
            succ[p].append(k)
    heap = [k for k, d in indeg.items() if d == 0]
    heapq.heapify(heap)
    order: list[str] = []
    while heap:
        node = heapq.heappop(heap)
        order.append(node)
        for s in succ[node]:
            indeg[s] -= 1
            if indeg[s] == 0:
                heapq.heappush(heap, s)
    if len(order) != len(preds):
        raise ValueError("graph has a cycle")
    return order


def find_cycle(preds: dict[str, list[str]]) -> list[str] | None:
    """Return one cycle as a closed path like [A, B, C, A], or None."""
    state: dict[str, int] = {}
    for root in sorted(preds):
        if state.get(root):
            continue
        stack = [(root, iter(sorted(preds[root])))]
        path = [root]
        state[root] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
                path.pop()
            elif state.get(nxt) == 1:
                cyc = path[path.index(nxt):] + [nxt]
                return cyc[::-1]
            elif not state.get(nxt):
                state[nxt] = 1
                stack.append((nxt, iter(sorted(preds[nxt]))))
                path.append(nxt)
    return None
