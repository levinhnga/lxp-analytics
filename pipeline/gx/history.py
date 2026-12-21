from __future__ import annotations

from uuid import UUID

from psycopg.types.json import Jsonb

from pipeline.gx.validation import QualityReport


def previous_counts(connection) -> dict[str, int]:
    rows = connection.execute(
        """
        SELECT stream, row_count
        FROM app.data_quality_streams
        WHERE run_id = (
            SELECT run_id FROM app.data_quality_runs
            WHERE outcome = 'succeeded'
            ORDER BY completed_at DESC, run_id DESC LIMIT 1
        )
        """
    )
    return dict(rows)


def save_report(connection, report: QualityReport) -> None:
    connection.execute(
        "DELETE FROM app.data_quality_runs WHERE observed_at < now() - interval '30 days'"
    )
    connection.execute(
        "INSERT INTO app.data_quality_runs (run_id, outcome, failure_reason) VALUES (%s, %s, %s)",
        (
            report.run_id,
            "failed" if report.critical_failures else "validated",
            "; ".join(report.critical_failures) if report.critical_failures else None,
        ),
    )
    with connection.cursor() as cursor:
        if report.streams:
            cursor.executemany(
                """
                INSERT INTO app.data_quality_streams
                    (run_id, stream, row_count, previous_count, good_count, bad_count, rule_counts, warnings)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        report.run_id,
                        stream.name,
                        stream.row_count,
                        stream.previous_count,
                        stream.row_count - stream.bad_count,
                        stream.bad_count,
                        Jsonb(stream.rule_counts),
                        Jsonb(stream.warnings),
                    )
                    for stream in report.streams
                ],
            )
        if report.samples:
            cursor.executemany(
                """
                INSERT INTO app.data_quality_samples (run_id, stream, source_id, failed_rules)
                VALUES (%s, %s, %s, %s)
                """,
                [(report.run_id, sample.stream, sample.source_id, list(sample.failed_rules)) for sample in report.samples],
            )


def mark_succeeded(connection, run_id: UUID) -> None:
    result = connection.execute(
        "UPDATE app.data_quality_runs SET outcome = 'succeeded', completed_at = now() "
        "WHERE run_id = %s AND outcome = 'validated'",
        (run_id,),
    )
    if result.rowcount != 1:
        raise RuntimeError(f"Validated GX quality run {run_id} was not found")
