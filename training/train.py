from __future__ import annotations

from pathlib import Path


def training_decision(rows: list[dict]) -> str:
    labeled = [row for row in rows if row.get("passed") is not None and row.get("runtime_ms") is not None]
    if len(labeled) < 50:
        return "skip"
    labels = {bool(row["passed"]) for row in labeled}
    if labels != {True, False}:
        return "skip"
    return "train"


def train(rows: list[dict], destination: Path) -> str:
    decision = training_decision(rows)
    if decision == "skip":
        return "skip"
    from sklearn.linear_model import LogisticRegression
    import joblib

    kinds = sorted({str(row.get("activity_kind") or "") for row in rows})
    features = []
    labels = []
    for row in rows:
        if row.get("passed") is None or row.get("runtime_ms") is None:
            continue
        kind = str(row.get("activity_kind") or "")
        features.append([float(row["runtime_ms"]), float(kinds.index(kind) if kind in kinds else -1)])
        labels.append(int(bool(row["passed"])))
    model = LogisticRegression(max_iter=200)
    model.fit(features, labels)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "kinds": kinds}, destination)
    return "trained"


def load_rows(dsn: str) -> list[dict]:
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT activity_kind, passed, runtime_ms
                FROM mart.learning_activity
                WHERE passed IS NOT NULL AND runtime_ms IS NOT NULL
                """
            )
            return list(cursor.fetchall())


def main() -> int:
    from shared.settings import Settings

    settings = Settings.load()
    if not settings.postgres_dsn:
        print("POSTGRES_DSN is not set. No model was written.")
        return 0
    rows = load_rows(settings.postgres_dsn)
    result = train(rows, settings.models_dir / "activity.joblib")
    if result == "skip":
        print("Activity labels are not stable enough to train. No model was written.")
    else:
        print(f"Wrote a local model to {settings.models_dir / 'activity.joblib'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
