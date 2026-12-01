#!/usr/bin/env bash
# Parallel ranged download: fetch_parallel.sh URL OUT [PARTS]
set -euo pipefail
url="$1"; out="$2"; parts="${3:-12}"
size=$(curl -sIL "$url" | awk 'tolower($1)=="content-length:"{print $2}' | tr -d '\r' | tail -1)
chunk=$(( (size + parts - 1) / parts ))
pids=()
for ((i=0;i<parts;i++)); do
  s=$((i*chunk)); e=$((s+chunk-1)); ((e>=size)) && e=$((size-1))
  (until curl -sfL -r "$s-$e" -o "$out.part$i" "$url" && [ "$(stat -f %z "$out.part$i")" -eq $((e-s+1)) ]; do sleep 2; done) &
  pids+=($!)
done
wait "${pids[@]}"
: > "$out"; for ((i=0;i<parts;i++)); do cat "$out.part$i" >> "$out"; rm "$out.part$i"; done
echo "done $out $(stat -f %z "$out") / $size"
