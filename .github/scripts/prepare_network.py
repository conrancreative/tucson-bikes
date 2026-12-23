"""Bootstrap an empty runner using reviewed OSM edges, without private sheet data."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path

import psycopg2

from import_bike_project_overrides import match_projects
from build_osm_pag_conflation import ROOT, SCOPE, prepare_sources
from import_osm_network import verify_local
from import_verified_facility import ingest


def seed_projects(connection):
    projects = json.loads((ROOT / "config/reviewed_project_edges.json").read_text())
    underpass = json.loads((ROOT / "config/4th_avenue_verified_facility.json").read_text())
    with connection.cursor() as c:
        verify_local(c)
        c.execute("select extract_sha256 from osm_network_snapshots where scope_key=%s", (SCOPE,))
        digest, = c.fetchone()
        # The original review pins the old city extract. Only carry it over if
        # all 11 underpass ways still have identical nodes, tags and geometry.
        c.execute("""select osm_id,node_ids,tags,st_asgeojson(geom,7)::json
                     from raw_osm_ways where scope_key=%s and osm_id=any(%s) order by osm_id""",
                  (SCOPE, [edge["way_id"] for edge in underpass["edges"]]))
        fingerprint = hashlib.sha256(json.dumps(c.fetchall(), sort_keys=True).encode()).hexdigest()
        if fingerprint != "49cd19b004b092f8d56dfc09ef2ba01d487f6a757104fd6f6e04ca68d5d69815":
            raise ValueError("Recheck 4th Avenue underpass evidence against the new OSM ways")
    # Dodge between the Grant carriageways is now unnamed. Keep this reviewed
    # junction eligible for the existing shared-node, 60 m connector check.
    print(match_projects(connection, projects, "config/reviewed_project_edges.json",
                         SCOPE, apply=True, junction_ways=[1472174917]))
    # Revalidate every underpass way, access tag and consecutive node pair on
    # the regional extract. Keep the original pinned review file untouched.
    print(ingest(connection, dict(underpass, scope_key=SCOPE, network_extract_sha256=digest), apply=True))


if __name__ == "__main__":
    cache = Path.home() / ".cache/tucson-bikes"
    with closing(psycopg2.connect(os.environ["DATABASE_URL"])) as db:
        with db.cursor() as cursor:
            verify_local(cursor)
            cursor.execute("select exists(select from osm_network_snapshots)")
            if cursor.fetchone()[0]:
                raise ValueError("Expected a fresh runner database")
        db.commit()
        prepare_sources(db, cache, cache / "arizona-latest.osm.pbf", refresh=True)
        with db:
            seed_projects(db)
