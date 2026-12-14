#!/bin/bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
sha=$1
printf '%s  %s\n' "$sha" SubNetGenesisIII-rc1.zip | sha256sum --strict -c -
(cd kit && sha256sum --quiet --strict -c SHA256SUMS)
test ! -e evidence
nohup python3 -IB -u kit/host.py "$sha" >runner.log 2>&1 </dev/null &
pid=$!
printf 'PID %s\nWork %s\nLog %s/runner.log\nReturn %s/SubNetGenesisIII-Return.tar.gz\n' "$pid" "$PWD" "$PWD" "$PWD"
printf 'Watching the background run. Ctrl+C stops only this watcher.\n'
tail --pid="$pid" -n +1 -f runner.log
wait "$pid" || true
sha256sum --strict -c SubNetGenesisIII-Return.tar.gz.sha256
cat SubNetGenesisIII-Return.tar.gz.sha256
printf '\nPaste that checksum in chat with the archive.\n'
printf 'Attach this file in the SubNet chat even if stopped\n%s/SubNetGenesisIII-Return.tar.gz\n' "$PWD"
