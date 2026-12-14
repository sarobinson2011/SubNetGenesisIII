"""Independent analytical replay of sg3-1. Run with python3 -IB."""
import hashlib
import itertools
import json
import re
import sys
from collections import Counter
from pathlib import Path

SPEC = {
    "budget": 2, "holdout_jobs": 4, "kinds": [0, 1, 2, 3, 4],
    "late": [0, 1], "premium": [1, 2], "rules": [0, 1, 2, 3],
    "profiles": {"short": [1, 2], "wide": [1, 2, 3]},
    "version": "sg3-1",
    "worlds": {"W01": "wide", "W02": "wide", "W03": "short", "W04": "wide"},
}
ARMS = ("adaptive", "fixed")
MODELS = tuple(itertools.product(SPEC["rules"], SPEC["premium"], SPEC["late"]))
TESTS = tuple(itertools.product(SPEC["kinds"], repeat=SPEC["holdout_jobs"]))
GRID = {p: tuple(itertools.product(SPEC["kinds"], lengths))
        for p, lengths in SPEC["profiles"].items()}
TARGETS = {
    "wide": {"adaptive": (16, 16), "fixed": (4, 28)},
    "short": {"adaptive": (0, 32), "fixed": (0, 56)},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def wire(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("ascii")


def verify(path, expected):
    # Equality against the unique reconstructed encoding also enforces JSON
    # types, duplicate-key exclusion, array order and the terminal newline.
    require(path.is_file() and not path.is_symlink(), f"expected file {path}")
    with path.open("rb") as stream:
        require(stream.read(len(expected) + 1) == expected, f"mismatch in {path}")


def read_seed(schedule, vm):
    require(re.fullmatch(r"sg3-[0-9a-f]{14}", vm), "invalid run ID")
    with schedule.open("rb") as stream:
        data = stream.read(128)
    match = re.fullmatch(rb'\{"run_id":"(sg3-[0-9a-f]{14})","seed":"([0-9a-f]{64})"\}\n', data)
    require(match and match[1] == vm.encode("ascii"), "invalid schedule or run ID")
    return match[2].decode("ascii")


def truths(seed, vm):
    out = {}
    for world in SPEC["worlds"]:
        key = f"{seed}:{vm}:{world}".encode("ascii")
        x = int.from_bytes(hashlib.sha256(key).digest(), "big")
        r = (x // 4) % 4
        if world == "W02":
            r = (out["W01"][0] + 1 + (x // 4) % 3) % 4
        out[world] = (r, 1 + (x // 2) % 2, x % 2)
    return out


def finish(model, prefix, shift=0):
    r, premium, late = model
    active = 1 + (r + shift) % 4
    n = len(prefix)
    return (n + r * prefix.count(0) + premium * prefix.count(active)
            + (late if n >= 3 else 0))


def probe(model, question, shift=0):
    kind, count = question
    return finish(model, (kind,) * count, shift)


def loss(support, questions):
    counts = Counter(tuple(probe(m, q) for q in questions) for m in support)
    return sum(size * size for size in counts.values())


def fixed_panel(grid):
    panel = ()
    while len(panel) < SPEC["budget"]:
        _, add = min((loss(MODELS, panel + (q,)), q) for q in grid if q not in panel)
        panel += (add,)
    while True:
        cost, _, _, candidate = min(
            (loss(MODELS, trial), i, q, trial)
            for i in range(len(panel)) for q in grid if q not in panel
            for trial in (panel[:i] + (q,) + panel[i + 1:],)
        )
        if cost >= loss(MODELS, panel):
            return panel
        panel = candidate


def experiment(grid, panel, answer):
    # The adaptive selector sees only the support and previously asked questions.
    support, used, trace = MODELS, set(), []
    for i in range(SPEC["budget"]):
        if panel is None:
            _, question = min((loss(support, (q,)), q) for q in grid if q not in used)
        else:
            question = panel[i]
        used.add(question)
        tick = answer(question)
        trace.append((*question, tick))
        support = tuple(m for m in support if probe(m, question) == tick)
    return trace, support


def prior(panels):
    result = {}
    for profile, grid in GRID.items():
        result[profile] = {}
        for arm in ARMS:
            sizes, second = [], set()
            for truth in MODELS:
                trace, support = experiment(grid, panels[profile][arm],
                                            lambda q: probe(truth, q))
                sizes.append(len(support))
                second.add(trace[1][:2])
            found, mass = sizes.count(1), sum(sizes)
            require((found, mass) == TARGETS[profile][arm], f"prior {profile} {arm}")
            if arm == "adaptive":
                require(len(second) >= 2, f"second questions {profile}")
            result[profile][arm] = {"identified": found, "support_sum": mass}
    return result


def forecast(support):
    if not support:
        return {"models": (), "status": "no_model", "ticks": None}
    return {"models": support, "status": "identified" if len(support) == 1 else "ambiguous",
            "ticks": [sorted({finish(m, jobs) for m in support}) for jobs in TESTS]}


def measure(world, arm, trace, prediction, vectors):
    ticks = prediction["ticks"] or []
    status, count = prediction["status"], len(prediction["models"])
    covered = sum(v[-1] in row for row, v in zip(ticks, vectors))
    if world != "W04":
        require(covered == len(TESTS), f"coverage {world} {arm}")
    if arm == "adaptive":
        if world in ("W01", "W02"):
            require(count == 1, f"identification {world}")
        elif world == "W03":
            require(count == 2 and any(len(row) > 1 for row in ticks), "W03 ambiguity")
        else:
            require(count == 0, "W04 contradiction")
            for kind, n, t in trace:
                require(any(probe(m, (kind, n)) == t for m in MODELS), "W04 marginal")
    return {"status": status, "survivors": count, "forecast": len(ticks),
            "coverage": covered, "set_size": sum(map(len, ticks))}


def replay(seed, vm, raw, checkpoint):
    panels = {p: {"adaptive": None, "fixed": fixed_panel(g)} for p, g in GRID.items()}
    score = {"run_id": vm, "prior": prior(panels), "worlds": {}}
    for arm in ARMS:
        score[arm] = dict.fromkeys(("identified", "ambiguous", "no_model",
                                    "forecast", "coverage", "set_size"), 0)
    traces, predictions, holdout = {}, {}, {}
    for world, model in truths(seed, vm).items():
        profile = SPEC["worlds"][world]
        shift = int(world == "W04")
        traces[world], predictions[world], score["worlds"][world] = {}, {}, {}
        for arm in ARMS:
            trace, support = experiment(GRID[profile], panels[profile][arm],
                                        lambda q: probe(model, q, shift))
            traces[world][arm] = trace
            predictions[world][arm] = forecast(support)
        vectors = [tuple(finish(model, jobs[:j], shift) for j in range(1, len(jobs) + 1))
                   for jobs in TESTS]
        holdout[world] = vectors
        for arm in ARMS:
            metric = measure(world, arm, traces[world][arm], predictions[world][arm], vectors)
            score["worlds"][world][arm] = metric
            score[arm][metric["status"]] += 1
            for key in ("forecast", "coverage", "set_size"):
                score[arm][key] += metric[key]

    files = {"run.json": traces, "predictions.json": predictions, "holdout.json": holdout}
    require({path.name for path in raw.iterdir()} == set(files), "raw inventory")
    for name, worlds in files.items():
        encoded = wire({"run_id": vm, "worlds": worlds})
        verify(raw / name, encoded)
        if name == "predictions.json":
            digest = hashlib.sha256(encoded).hexdigest()
            verify(checkpoint, f"PREDICTIONS_SHA256 {digest}\n".encode("ascii"))
    score["empirical_pass"] = True
    return score


def main(args):
    require(len(args) == 6, "expected problem.json schedule.json VM raw checkpoint.txt score.json")
    problem, schedule, vm, raw, checkpoint, output = args
    verify(Path(problem), wire(SPEC))
    seed = read_seed(Path(schedule), vm)
    result = replay(seed, vm, Path(raw), Path(checkpoint))
    Path(output).write_bytes(wire(result))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, OSError) as exc:
        sys.exit(f"formal replay rejected: {exc}")
