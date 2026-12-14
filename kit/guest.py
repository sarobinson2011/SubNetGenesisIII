"""Every trial starts with a new single-server FIFO and all jobs present."""
from collections import deque


def simulate(truth, jobs):
    rule, premium, late, active_kind = truth
    queue = deque(jobs)
    tick = 0
    completions = []
    while queue:
        kind = queue.popleft()
        if len(completions) == 2:
            tick += late
        tick += 1
        if kind == 0:
            tick += rule
        if kind == active_kind:
            tick += premium
        completions.append(tick)
    return completions


def observe(truth, probe):
    kind, count = probe
    return simulate(truth, [kind] * count)[-1]
