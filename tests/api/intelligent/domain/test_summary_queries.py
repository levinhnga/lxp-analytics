import os

import psycopg
import pytest
from psycopg.rows import dict_row

from api.intelligent.domain.datasets import read_named_dataset
from tests.conftest import OTHER, ROOT, TENANT, USER


def test_summaries_and_course_migration_in_isolated_postgres():
    dsn = os.environ.get("TEST_ANALYTICS_DSN")
    if not dsn:
        pytest.skip("set TEST_ANALYTICS_DSN to an isolated analytics_expansion_test database")
    with psycopg.connect(dsn) as connection:
        assert connection.execute("SELECT current_database()").fetchone()[0] == "analytics_expansion_test"
        if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = 'simzy_app'").fetchone():
            connection.execute("CREATE ROLE simzy_app")
        for schema in ("raw", "staging", "mart", "app"):
            connection.execute(f"CREATE SCHEMA {schema} AUTHORIZATION simzy_app")
        connection.execute("SET LOCAL ROLE simzy_app")
        connection.execute("""
            CREATE TABLE raw.courses (
                tenant_id uuid, course_id integer, name text, is_active boolean,
                is_deleted boolean, course_type integer, extracted_at timestamptz
            );
            CREATE TABLE staging.courses (LIKE raw.courses);
            CREATE VIEW mart.courses AS SELECT * FROM raw.courses;
            CREATE TABLE app.load_state (id integer PRIMARY KEY, last_batch_at timestamptz);
            INSERT INTO app.load_state VALUES (1, now());
            CREATE TABLE mart.enrollments (tenant_id uuid, course_id integer, user_id uuid);
            CREATE TABLE mart.completions (tenant_id uuid, course_id integer, user_id uuid);
            CREATE TABLE mart.users (
                tenant_id uuid, region text, country text, is_active boolean,
                is_deleted boolean, is_anonymous boolean
            );
            CREATE TABLE mart.learning_activity (
                tenant_id uuid, user_id uuid, passed boolean, occurred_at timestamptz
            );
            CREATE TABLE mart.marketing_delivery (
                tenant_id uuid, sent_at timestamptz, opened_at timestamptz, clicked_at timestamptz
            )
        """)
        connection.execute(
            "INSERT INTO raw.courses VALUES (%s, 1, 'Course', true, false, 1, now()), "
            "(%s, 1, 'Other tenant', true, false, 1, now())",
            (TENANT, OTHER),
        )
        migration = (ROOT / "sql" / "05-course-created-at.sql").read_text()
        connection.execute(migration.replace("BEGIN;", "", 1).rsplit("COMMIT;", 1)[0])

        def reader(statement, tenant, limit):
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(statement, (tenant, limit))
                return list(cursor.fetchall())

        summary = read_named_dataset(reader, TENANT, "mart.course_summary")[0]
        assert summary["courses"] == 1
        assert read_named_dataset(reader, TENANT, "mart.course_creation_summary")[0] == {
            "status": "unavailable", "reason": "Course creation dates are incomplete."
        }

        connection.execute("UPDATE raw.courses SET created_at = now() - interval '1 day'")
        other_user = "22222222-2222-2222-2222-222222222222"
        connection.execute(
            "INSERT INTO mart.enrollments VALUES (%s, 1, %s), (%s, 1, %s), "
            "(%s, 1, %s), (%s, 1, %s)",
            (TENANT, USER, TENANT, USER, TENANT, other_user, OTHER, USER),
        )
        connection.execute(
            "INSERT INTO mart.completions VALUES (%s, 1, %s), (%s, 1, %s), (%s, 1, %s)",
            (TENANT, USER, TENANT, USER, OTHER, other_user),
        )
        connection.execute(
            "INSERT INTO mart.users VALUES (%s, 'Europe', 'France', true, false, false), "
            "(%s, 'Europe', 'France', true, false, true), (%s, 'Europe', 'France', true, false, false)",
            (TENANT, TENANT, OTHER),
        )
        connection.execute(
            "INSERT INTO mart.learning_activity VALUES (%s, %s, true, now()), "
            "(%s, %s, false, now() - interval '40 days'), (%s, %s, true, now())",
            (TENANT, USER, TENANT, USER, OTHER, USER),
        )
        connection.execute(
            "INSERT INTO mart.marketing_delivery VALUES (%s, now(), now(), NULL), "
            "(%s, now(), now(), now())",
            (TENANT, OTHER),
        )

        summary = read_named_dataset(reader, TENANT, "mart.course_creation_summary")[0]
        assert summary["courses_created_last_30_days"] == 1
        course = read_named_dataset(reader, TENANT, "mart.course_performance")[0]
        assert (course["name"], course["enrollments"], course["completions"]) == ("Course", 2, 1)
        assert course["created_at"] is not None
        assert read_named_dataset(reader, TENANT, "mart.learners_by_country")[0]["learners"] == 1
        activity = read_named_dataset(reader, TENANT, "mart.activity_summary")[0]
        assert (activity["activity_records"], activity["passed_records"], activity["activity_records_last_30_days"]) == (2, 1, 1)
        campaign = read_named_dataset(reader, TENANT, "mart.campaign_summary")[0]
        assert (campaign["sent"], campaign["opened"], campaign["clicked"]) == (1, 1, 0)
        connection.rollback()
