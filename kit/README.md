# SubNetGenesis III · When no explanation fits

Each simulated queue gets two questions per strategy. Genesis III assembles 16 competing rules from three primitives, chooses the next experiment to separate the remaining rules and commits forecasts before revealing validation results. The comparator designs both questions before seeing any answers. Neither strategy is given the true rule.

## How to read the result

- **Identified** means exactly one rule survives within the allowed family.
- **Ambiguous** means the available measurements leave several explanations. The forecast must retain every finish time still possible.
- **No model** means every candidate contradicts at least one answer. The policy must withhold forecasts and preserve the evidence of disagreement.

The validation set contains all 625 four-job queues in each of four worlds. Only queues of at most three jobs can be probed. In the short profile even a third job is unavailable. One hidden queue deliberately breaks the assumed connection between two costs. Success in that world means detecting the contradiction. Discovering a replacement rule is outside this gate.

All observations are exact simulated ticks. The policy knows the permitted rule family and uses an audited local API. The runner and operator are trusted to enforce the order of events and visibility of data. This is a bounded simulation in a single isolated guest. It does not measure live services.

## Ubuntu operator

Use the provided pinned command from a fresh directory as the normal Multipass user. The Ubuntu host needs KVM, four CPUs, 6 GiB available memory and 10 GiB free disk. One disposable Ubuntu 24.04 VM uses 4 CPUs, 4 GiB memory and 8 GiB disk. The guest experiment uses a loopback-only namespace. Host provisioning may need an image download.

Keep the host awake. Ctrl+C stops the watcher only. The printed workspace contains runner.log and status.json. Return SubNetGenesisIII-Return.tar.gz privately with the operator SHA-256 even on STOPPED. Keep the directory until acceptance. Do not rerun an eligible attempt. If ownership validation fails the VM may be retained for inspection.

## Evidence review

Keep the original ZIP and return in a fresh directory. Verify both against the independently supplied digests KIT_SHA and RETURN_SHA. Extract the trusted ZIP into kit. Never execute code from the return.

    python3 -IB kit/first.py SubNetGenesisIII-rc1.zip "$KIT_SHA" SubNetGenesisIII-Return.tar.gz "$RETURN_SHA" sealed
    sha256sum sealed/formal.json

Record the independent first verdict before comparing it with Engineering.

    python3 -IB kit/review.py SubNetGenesisIII-rc1.zip "$KIT_SHA" SubNetGenesisIII-Return.tar.gz "$RETURN_SHA" comparison
    cmp sealed/formal.json comparison/score1.json
    cat comparison/comparison.json

Inspect empirical_pass in the sealed score and the control results, custody, cleanup and agreement in the comparison. See comparison/decisions.md for branch explanations and ANCHOR.md for acceptance. Keep the return and its derivatives outside Git.
