#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
image=ghcr.io/valhalla/valhalla@sha256:a2ed280ae897a701bc79af9728a62519342439007b4edf6e45a043be445ec8a2
source_dir="$HOME/.local/share/tucson-bikes/osrm/tucson-loop-conflation"
output="$HOME/.local/share/tucson-bikes/valhalla"
mkdir -p "$output"
version=$(.venv/bin/python - "$source_dir" <<'PY'
import json,sys,re
from pathlib import Path
root=Path(sys.argv[1])
summary=json.loads((root/'conflation_summary.json').read_text())
version=summary['graph_version']
if (summary['scope']!='tucson_loop' or not re.fullmatch(r'graph-[0-9TZ]+',version)
    or version!=json.loads((root/'manifest.json').read_text())['graph_version']):
    raise SystemExit('Expected a matching Tucson/Loop graph.')
print(version)
PY
)
pbf="$source_dir/network.osm.pbf"
digest=$(shasum -a 256 "$pbf" | cut -d' ' -f1)
target="$output/$version-$digest-${image##*:}"
if [[ ! -d "$target" ]]; then
  stage=$(mktemp -d "$output/stage.XXXXXX")
  trap 'rm -rf "$stage"' EXIT
  docker run --rm --memory 4g --cpus 3 -v "$pbf:/input.osm.pbf:ro" -v "$stage:/data" \
    --entrypoint sh "$image" -ec '
      valhalla_build_config | python3 -c "import json,sys
c=json.load(sys.stdin)
c[\"mjolnir\"].pop(\"tile_extract\",None)
c[\"loki\"][\"actions\"]=[\"route\",\"status\"]
json.dump(c,sys.stdout)" > /data/service.json
      valhalla_build_tiles -j 3 -c /data/service.json /input.osm.pbf'
  test -n "$(find "$stage/valhalla" -name '*.gph' -print -quit)"
  echo "$image" > "$stage/ready"
  echo "$version" > "$stage/graph_version"
  mv "$stage" "$target"
  trap - EXIT
fi
[[ "$(cat "$target/ready")" = "$image" && -f "$target/service.json" ]] || exit 1
basename "$target" > "$output/latest"
[[ "${1:-}" != --build-only ]] || exit 0
name=tucson-bikes-valhalla
if docker container inspect "$name" >/dev/null 2>&1; then
  [[ "$(docker inspect -f '{{index .Config.Labels "project"}}' "$name")" = tucson-bikes-valhalla ]] || exit 1
  docker rm -f "$name"
fi
docker run -d --name "$name" --label project=tucson-bikes-valhalla -p 127.0.0.1:8002:8002 \
  -v "$target:/data:ro" -v "$PWD/valhalla_router.py:/app/valhalla_router.py:ro" \
  -v "$PWD/valhalla_runtime.py:/app/valhalla_runtime.py:ro" -v "$PWD/routing/valhalla.json:/app/routing/valhalla.json:ro" \
  --entrypoint python3 "$image" -B /app/valhalla_runtime.py --local
for i in {1..60}; do
  if curl -fs http://127.0.0.1:8002/status >/dev/null; then
    echo "Valhalla ready at http://127.0.0.1:8002 ($version)"
    exit 0
  fi
  sleep .5
done
docker logs --tail 20 "$name"
exit 1
