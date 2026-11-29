"""Private research destination; GIS DATABASE_URL is never repointed."""
import os
import psycopg2
from psycopg2.extensions import parse_dsn
from import_osm_network import verify_local

BETA_PROJECT = "vgnopbfogtuwtkgwsqxu"

def environment():
    value = os.getenv("RESEARCH_ENVIRONMENT", "local")
    if value not in ("local", "beta"):
        raise ValueError("RESEARCH_ENVIRONMENT must be local or beta.")
    return value

def connect():
    target = environment()
    dsn = os.getenv("RESEARCH_DATABASE_URL")
    if target == "beta":
        if not dsn:
            raise ValueError("Set RESEARCH_DATABASE_URL for the beta research database.")
        settings = parse_dsn(dsn)
        host = settings.get("host", "")
        direct = host == f"db.{BETA_PROJECT}.supabase.co" and settings.get("user") == "postgres"
        pooler = host.endswith(".pooler.supabase.com") and settings.get("user") == f"postgres.{BETA_PROJECT}"
        if not (direct or pooler) or settings.get("dbname") != "postgres":
            raise ValueError("Research connection must target the approved Tucson Bikes beta project.")
        if settings.get("sslmode") not in ("require", "verify-ca", "verify-full"):
            raise ValueError("The beta research connection requires SSL.")
    else:
        if dsn:
            raise ValueError("Set RESEARCH_ENVIRONMENT=beta to use a separate research connection.")
        dsn = os.environ["DATABASE_URL"]
    connection = psycopg2.connect(dsn, connect_timeout=10)
    try:
        with connection.cursor() as cursor:
            if target == "local":
                verify_local(cursor)
            else:
                cursor.execute("select current_database(), to_regclass('public.route_research_requests')")
                database, table = cursor.fetchone()
                if database != "postgres" or table is None:
                    raise ValueError("Beta research schema is missing.")
        # Pin unqualified research table names to public, not a role-named schema.
        with connection.cursor() as cursor:
            cursor.execute("set search_path to public")
        connection.commit()
    except Exception:
        connection.close()
        raise
    return connection
