"""Run independent sessions, commit exact forecasts, then obtain fresh holdouts."""
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import re
import sys

# Isolated Python excludes the script directory. Import the pinned siblings.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import guest
import policy
from schedule import canonical, checked_problem, write_once


def derive_worlds(problem, schedule, vm):
    record = json.loads(schedule.decode("ascii"))
    seed = record.get("seed") if type(record) is dict else None
    # Comparing all bytes also excludes duplicate fields and alternate spellings.
    if (type(seed) is not str or not re.fullmatch(r"[a-f0-9]{64}", seed)
            or schedule != canonical({"run_id": vm, "seed": seed})):
        raise ValueError("invalid schedule or VM mismatch")

    worlds = {}
    for name in sorted(problem["worlds"]):
        material = f"{seed}:{vm}:{name}".encode("ascii")
        x = int.from_bytes(hashlib.sha256(material).digest(), "big")
        rule = (x // 4) % 4
        if name == "W02":
            rule = (worlds["W01"][0] + 1 + (x // 4) % 3) % 4
        active = ((rule + 1) % 4) + 1 if name == "W04" else rule + 1
        worlds[name] = (rule, 1 + (x // 2) % 2, x % 2, active)
    return worlds


def collect(problem, worlds):
    # Construct both fixed panels before any observations. Pass only public
    # grammar parameters and lengths, keeping the world-to-profile map here.
    designs = {
        profile: policy.Design(kinds=problem["kinds"], counts=counts,
                               rules=problem["rules"], premium=problem["premium"],
                               late=problem["late"], budget=problem["budget"],
                               holdout_jobs=problem["holdout_jobs"])
        for profile, counts in problem["profiles"].items()
    }
    traces, forecasts = {}, {}
    for name, truth in worlds.items():
        design = designs[problem["worlds"][name]]
        traces[name], forecasts[name] = {}, {}
        for arm in ("adaptive", "fixed"):
            session = policy.Policy(design, arm)
            trace = []
            for _ in range(problem["budget"]):
                probe = session.next_probe()
                tick = guest.observe(truth, probe)
                session.observe(tick)
                trace.append([*probe, tick])
            traces[name][arm] = trace
            forecasts[name][arm] = session.forecast()
    return traces, forecasts


def validate(problem, worlds):
    return {name: [guest.simulate(truth, jobs)
                   for jobs in product(problem["kinds"], repeat=problem["holdout_jobs"])]
            for name, truth in worlds.items()}


def main(problem_path, schedule_path, vm, raw_path):
    problem = checked_problem(Path(problem_path).read_bytes(), vm)
    worlds = derive_worlds(problem, Path(schedule_path).read_bytes(), vm)
    raw = Path(raw_path)
    raw.mkdir(mode=0o700)

    def record(name, data):
        payload = canonical({"run_id": vm, "worlds": data})
        write_once(raw / name, payload)
        return payload

    traces, forecasts = collect(problem, worlds)
    record("run.json", traces)
    predictions = record("predictions.json", forecasts)
    print("PREDICTIONS_SHA256", hashlib.sha256(predictions).hexdigest(), flush=True)
    record("holdout.json", validate(problem, worlds))


if __name__ == "__main__":
    os.umask(0o077)
    main(*sys.argv[1:])
