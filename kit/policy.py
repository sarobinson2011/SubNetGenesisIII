"""Probe design and inference from public grammar parameters and probe ticks."""
from collections import Counter
from itertools import product


def finish(model, jobs):
    """Analytical last tick under the candidate's coupling rule."""
    rule, premium, late = model
    return (len(jobs) + rule * jobs.count(0) + premium * jobs.count(rule + 1)
            + (late if len(jobs) >= 3 else 0))


def loss(signatures):
    return sum(size * size for size in Counter(signatures).values())


def fixed_panel(prior, answers, budget):
    """Optimize the joint partition of the original prior before observing."""
    def joint(panel):
        return loss(tuple(answers[q][m] for q in panel) for m in prior)

    panel = ()
    for _ in range(budget):
        score, probe = min((joint(panel + (q,)), q)
                           for q in answers if q not in panel)
        panel += (probe,)

    while True:
        # Tuple order breaks ties by position and then by (kind, count).
        best, index, probe = min(
            (joint(panel[:i] + (q,) + panel[i+1:]), i, q)
            for i in range(budget) for q in answers if q not in panel)
        if best >= score:
            return panel
        panel = panel[:index] + (probe,) + panel[index+1:]
        score = best


class Design:
    """A profile's public tables are shared read-only between fresh sessions."""
    def __init__(self, *, kinds, counts, rules, premium, late, budget, holdout_jobs):
        self.budget = budget
        self.prior = tuple(product(rules, premium, late))
        self.answers = {
            (k, n): {m: finish(m, (k,) * n) for m in self.prior}
            for k, n in product(kinds, counts)
        }
        self.panel = fixed_panel(self.prior, self.answers, budget)
        self.workloads = tuple(product(kinds, repeat=holdout_jobs))


class Policy:
    """One arm's independent history. Its sole observation input is a tick."""
    def __init__(self, design, arm):
        if arm not in ("adaptive", "fixed"):
            raise ValueError("unknown arm")
        self.design = design
        self.arm = arm
        self.support = design.prior
        self.used = []
        self.pending = None

    def next_probe(self):
        if self.pending is not None or len(self.used) >= self.design.budget:
            raise ValueError("unexpected probe request")
        if self.arm == "fixed":
            self.pending = self.design.panel[len(self.used)]
        else:
            _, self.pending = min(
                (loss(ticks[m] for m in self.support), q)
                for q, ticks in self.design.answers.items() if q not in self.used)
        return self.pending

    def observe(self, tick):
        if self.pending is None or type(tick) is not int:
            raise ValueError("unexpected observation")
        ticks = self.design.answers[self.pending]
        self.support = tuple(m for m in self.support if ticks[m] == tick)
        self.used.append(self.pending)
        self.pending = None

    def forecast(self):
        if len(self.used) != self.design.budget:
            raise ValueError("incomplete observations")
        if not self.support:
            return {"status": "no_model", "models": [], "ticks": None}
        status = "identified" if len(self.support) == 1 else "ambiguous"
        predictions = [sorted({finish(m, jobs) for m in self.support})
                       for jobs in self.design.workloads]
        return {"status": status, "models": self.support, "ticks": predictions}
