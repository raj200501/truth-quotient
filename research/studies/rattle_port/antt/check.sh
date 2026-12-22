#!/usr/bin/env bash
# Check the AnTT proof. Usage: antt/check.sh /path/to/rattle/antt   (built with
# `cargo build --release -p antt -p antt-core`). Writes antt-project.json for that path,
# checks with a fresh cache, then rechecks both exact theorems with AnTT's slow kernel.
set -euo pipefail
ANTT=$(cd "$1" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
cat > "$HERE/antt-project.json" <<JSON
{"name": "tq", "mounts": {"std": "$ANTT/lib", "native": "$ANTT/lib/native"}, "native-extensions": ["nat"]}
JSON
export ANTT_CACHE_DIR=$(mktemp -d)
cd "$HERE"
"$ANTT/target/release/antt" check src
for name in tq.TopK.Order.exact tq.PostOrder.exact-posts; do
  echo "$name:"
  "$ANTT/target/release/antt-core" --allow-native-ext nat --show "$name" "$ANTT_CACHE_DIR" | tail -2
done
