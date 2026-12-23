"""Copy only public GIS inputs from the ingestion session pooler into empty runner PostGIS."""
import os
from tempfile import TemporaryFile

import psycopg2

from import_osm_network import verify_local


def copy_inputs(source, target):
    source.set_session(readonly=True, isolation_level="REPEATABLE READ")
    with source.cursor() as src, target.cursor() as dst:
        verify_local(dst)
        for table in ("ref_wards", "raw_pag_bikeways", "raw_pag_bikemap_features",
                      "raw_tugo_gbfs_snapshots"):
            # Explicit destination column order also tolerates extra hosted columns.
            dst.execute(f"select * from public.{table} limit 0")
            columns = ", ".join(field.name for field in dst.description)
            view = "preview_tugo_gbfs_feeds" if table == "raw_tugo_gbfs_snapshots" else table
            with TemporaryFile() as data:
                src.copy_expert(f"copy (select {columns} from public.{view}) to stdout", data)
                data.seek(0)
                dst.copy_expert(f"copy public.{table} ({columns}) from stdin", data)
            dst.execute(f"select count(*) from public.{table}")
            count = dst.fetchone()[0]
            print(table, count)
            if (table == "ref_wards" and count != 6) or (not count and table != "raw_tugo_gbfs_snapshots"):
                raise ValueError(f"Incomplete map input: {table}")
            dst.execute(f"analyze public.{table}")


if __name__ == "__main__":
    with psycopg2.connect(os.environ["INGEST_DATABASE_URL"], connect_timeout=15) as source, \
            psycopg2.connect(os.environ["DATABASE_URL"]) as target:
        copy_inputs(source, target)
