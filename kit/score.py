"""Independent Genesis III replay. Regenerate the entire wire image by event stepping."""

import hashlib
import json
import re
import sys
from collections import Counter
from itertools import product
from pathlib import Path


PROFILES = {"short": (1, 2), "wide": (1, 2, 3)}
WORLDS = {"W01": "wide", "W02": "wide", "W03": "short", "W04": "wide"}
KINDS = tuple(range(5))
RULES, PREMIUM, LATE = tuple(range(4)), (1, 2), (0, 1)
MODELS = tuple(product(RULES, PREMIUM, LATE))
HOLDOUT = tuple(product(KINDS, repeat=4))
ARMS = ("adaptive", "fixed")
PROBLEM = dict(budget=2, holdout_jobs=4, kinds=KINDS, late=LATE, premium=PREMIUM,
               profiles=PROFILES, rules=RULES, version="sg3-1", worlds=WORLDS)


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def read_input(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"invalid file {path.name}")
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def verify(path, expected):
    # Byte equality also enforces unique keys, numeric types and the terminal LF.
    if read_input(path, len(expected)) != expected:
        raise ValueError(f"mismatch in {path.name}")


def derive(schedule, vm):
    if not re.fullmatch(r"sg3-[a-f0-9]{14}", vm):
        raise ValueError("invalid run ID")
    pattern = b'{"run_id":"' + vm.encode("ascii") + b'","seed":"([a-f0-9]{64})"}\n'
    match = re.fullmatch(pattern, read_input(schedule, 128))
    if not match:
        raise ValueError("invalid schedule")
    seed = match[1].decode("ascii")
    truths = {}
    for world in WORLDS:
        digest = hashlib.sha256(f"{seed}:{vm}:{world}".encode("ascii")).digest()
        x = int.from_bytes(digest, "big")
        r = (x // 4) % 4
        if world == "W02":
            r = (truths["W01"][0] + 1 + (x // 4) % 3) % 4
        truths[world] = (r, 1 + (x // 2) % 2, x % 2)
    return truths


def step(model, jobs, shifted=False):
    r, premium, idle = model
    active = 1 + ((r + 1) % 4 if shifted else r)
    clock = 0
    completed = []
    for kind in jobs:
        if len(completed) == 2:
            clock += idle
        remaining = 1
        if kind == 0:
            remaining += r
        if kind == active:
            remaining += premium
        while remaining:
            clock += 1
            remaining -= 1
        completed.append(clock)
    return completed


def answer(model, question, shifted=False):
    kind, n = question
    return step(model, (kind,) * n, shifted)[-1]


def loss(support, panel):
    groups = Counter(tuple(answer(m, q) for q in panel) for m in support)
    return sum(size * size for size in groups.values())


def fixed_panel(questions):
    panel = []
    while len(panel) < 2:
        _, choice = min((loss(MODELS, panel + [q]), q) for q in questions if q not in panel)
        panel.append(choice)
    while True:
        edits = []
        for i in range(2):
            for q in questions:
                if q not in panel:
                    trial = panel.copy()
                    trial[i] = q
                    edits.append((loss(MODELS, trial), i, q))
        best, i, q = min(edits)
        if best >= loss(MODELS, panel):
            return tuple(panel)
        panel[i] = q


def replay(questions, panel, observe):
    support = MODELS
    unused = set(questions)
    trace = []
    for i in range(2):
        if panel is None:
            _, q = min((loss(support, [q]), q) for q in unused)
        else:
            q = panel[i]
        unused.remove(q)
        tick = observe(q)
        trace.append((*q, tick))
        support = tuple(m for m in support if answer(m, q) == tick)
    return trace, support


def forecast(support):
    if not support:
        return dict(models=support, status="no_model", ticks=None)
    ticks = [sorted({step(m, jobs)[-1] for m in support}) for jobs in HOLDOUT]
    status = "identified" if len(support) == 1 else "ambiguous"
    return dict(models=support, status=status, ticks=ticks)


def exhaustive(designs):
    targets = {"wide": {"adaptive": (16, 16), "fixed": (4, 28)},
               "short": {"adaptive": (0, 32), "fixed": (0, 56)}}
    prior = {}
    passed = True
    for profile, design in designs.items():
        prior[profile] = {}
        for arm in ARMS:
            seconds = set()
            sizes = []
            for truth in MODELS:
                trace, support = replay(*design[arm], lambda q: answer(truth, q))
                seconds.add(trace[1][:2])
                sizes.append(len(support))
            counts = sizes.count(1), sum(sizes)
            prior[profile][arm] = dict(identified=counts[0], support_sum=counts[1])
            passed &= counts == targets[profile][arm]
            if arm == "adaptive":
                passed &= len(seconds) >= 2
    return prior, passed


def evaluate(vm, truths, raw, checkpoint):
    designs = {}
    for profile, lengths in PROFILES.items():
        questions = tuple(product(KINDS, lengths))
        designs[profile] = dict(adaptive=(questions, None), fixed=(questions, fixed_panel(questions)))
    prior, passed = exhaustive(designs)
    totals = {arm: dict(identified=0, ambiguous=0, no_model=0, forecast=0, coverage=0,
                        set_size=0) for arm in ARMS}
    runs, predictions, holdouts, worlds = {}, {}, {}, {}
    for world, profile in WORLDS.items():
        truth = truths[world]
        shifted = world == "W04"
        runs[world], predictions[world], worlds[world] = {}, {}, {}
        vectors = holdouts[world] = [step(truth, jobs, shifted) for jobs in HOLDOUT]
        for arm in ARMS:
            trace, support = replay(*designs[profile][arm], lambda q: answer(truth, q, shifted))
            runs[world][arm] = trace
            prediction = predictions[world][arm] = forecast(support)
            ticks = prediction["ticks"] or []
            coverage = sum(v[-1] in allowed for v, allowed in zip(vectors, ticks))
            counts = dict(coverage=coverage, forecast=len(ticks), set_size=sum(map(len, ticks)))
            status = prediction["status"]
            worlds[world][arm] = dict(status=status, survivors=len(support), **counts)
            totals[arm][status] += 1
            for key, value in counts.items():
                totals[arm][key] += value
            if not shifted:
                passed &= coverage == len(HOLDOUT)
            if arm == "adaptive":
                if shifted:
                    passed &= not support
                    for k, n, tick in trace:
                        passed &= any(answer(m, (k, n)) == tick for m in MODELS)
                elif world == "W03":
                    passed &= len(support) == 2 and any(len(t) == 2 for t in ticks)
                else:
                    passed &= len(support) == 1

    files = {"run.json": runs, "predictions.json": predictions, "holdout.json": holdouts}
    if raw.is_symlink() or {p.name for p in raw.iterdir()} != set(files):
        raise ValueError("invalid raw directory")
    for name, data in files.items():
        expected = wire(dict(run_id=vm, worlds=data))
        verify(raw / name, expected)
        if name == "predictions.json":
            digest = hashlib.sha256(expected).hexdigest()
            verify(checkpoint, f"PREDICTIONS_SHA256 {digest}\n".encode("ascii"))
    return dict(run_id=vm, empirical_pass=passed, prior=prior, worlds=worlds, **totals)


def main():
    if len(sys.argv) != 7:
        raise ValueError("usage: score.py problem.json schedule.json VM raw checkpoint.txt score.json")
    problem, schedule, vm, raw, checkpoint, output = sys.argv[1:]
    verify(Path(problem), wire(PROBLEM))
    report = evaluate(vm, derive(Path(schedule), vm), Path(raw), Path(checkpoint))
    with Path(output).open("xb") as stream:
        stream.write(wire(report))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"score: {exc}")
