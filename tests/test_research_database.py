import os
import unittest
from unittest.mock import patch, MagicMock
import research_database as db

class ResearchDestinationTests(unittest.TestCase):
    def test_beta_requires_separate_connection(self):
        with patch.dict(os.environ, {"RESEARCH_ENVIRONMENT": "beta"}, clear=True):
            with self.assertRaises(ValueError):
                db.connect()

    def test_rejects_production_and_unencrypted_targets_before_connecting(self):
        for dsn in [
            "postgresql://postgres:unused@db.zcbcweteictqafpipkuk.supabase.co/postgres?sslmode=require",
            f"postgresql://postgres.{db.BETA_PROJECT}:unused@aws-0-us-west-1.pooler.supabase.com/postgres",
            f"postgresql://postgres:unused@db.{db.BETA_PROJECT}.supabase.co/wrong?sslmode=require",
        ]:
            with self.subTest(dsn=dsn), patch.dict(os.environ, {"RESEARCH_ENVIRONMENT":"beta","RESEARCH_DATABASE_URL":dsn}, clear=True), patch.object(db.psycopg2, "connect") as connect:
                with self.assertRaises(ValueError):
                    db.connect()
                connect.assert_not_called()

    def test_beta_project_schema_checked_and_search_path_pinned(self):
        dsn = f"postgresql://postgres.{db.BETA_PROJECT}:unused@aws-0-us-west-1.pooler.supabase.com/postgres?sslmode=require"
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value.fetchone.return_value = ("postgres","route_research_requests")
        with patch.dict(os.environ, {"RESEARCH_ENVIRONMENT":"beta","RESEARCH_DATABASE_URL":dsn}, clear=True), patch.object(db.psycopg2,"connect",return_value=connection):
            self.assertIs(db.connect(),connection)
            connection.commit.assert_called_once()

    def test_local_rejects_implicit_remote_switch(self):
        with patch.dict(os.environ, {"RESEARCH_DATABASE_URL":"anything"}, clear=True):
            with self.assertRaises(ValueError):
                db.connect()
