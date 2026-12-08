#!/usr/bin/env bash
set -euo pipefail
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
IMAGE='ghcr.io/project-osrm/osrm-backend@sha256:729461bcc9ae9e6aafa92c0f93db9b060a32e85d5e72092c01ae4a4a9f1eb564'
DATA="${1:?Usage: ./run_osrm_local.sh /absolute/path/to/export [--build-only]}"
[[ "$DATA" = /* && -f "$DATA/manifest.json" && -f "$DATA/network.osm.pbf" ]] || { echo 'Provide an absolute exported artifact directory.' >&2; exit 1; }
run() { docker run --rm --cpus=2 --memory=2g -w /opt -v "$DATA:/data" "$IMAGE" "$@"; }
run osrm-extract --threads 2 -p /data/bicycle.lua /data/network.osm.pbf
run osrm-partition --threads 2 /data/network.osrm
if [[ -f "$DATA/turns.csv" ]]; then
  run osrm-customize --threads 2 --turn-penalty-file /data/turns.csv /data/network.osrm
else
  run osrm-customize --threads 2 /data/network.osrm
fi
printf '%s\n' "$IMAGE" > "$DATA/image.txt"
if [[ "${2:-}" = --build-only ]]; then exit 0; fi
if docker container inspect tucson-bikes-osrm-local >/dev/null 2>&1; then
  echo 'Container tucson-bikes-osrm-local already exists; stop/remove it explicitly before restarting.' >&2
  exit 1
fi
docker run -d --name tucson-bikes-osrm-local --label project=tucson-bikes-local --cpus=2 --memory=1g \
  -p 127.0.0.1:5001:5000 -v "$DATA:/data:ro" "$IMAGE" \
  osrm-routed --algorithm mld --threads 2 /data/network.osrm
printf 'Local OSRM: http://127.0.0.1:5001 (no public listener)\n'
