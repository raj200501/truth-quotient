#!/usr/bin/env bash
# Check the AnTT proof. Usage: antt/check.sh /path/to/rattle/antt   (built with
# `cargo build --release -p antt -p antt-core`). Writes antt-project.json for that path,
# checks with a fresh cache, then rechecks `exact` with AnTT's slow kernel.
set -euo pipefail
ANTT=$(cd "$1" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
cat > "$HERE/antt-project.json" <<JSON
{"name": "tq", "mounts": {"std": "$ANTT/lib", "native": "$ANTT/lib/native"}, "native-extensions": ["nat"]}
JSON
export ANTT_CACHE_DIR=$(mktemp -d)
cd "$HERE"
"$ANTT/target/release/antt" check src
"$ANTT/target/release/antt-core" --allow-native-ext nat --show tq.TopK.Order.exact "$ANTT_CACHE_DIR" | tail -2
