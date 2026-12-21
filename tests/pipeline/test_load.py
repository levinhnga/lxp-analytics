from pipeline.load import finish_load, load_frames


class FakeTxn:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeConn:
    def __init__(self):
        self.statements = []

    def transaction(self):
        return FakeTxn()

    def execute(self, statement, params=None):
        self.statements.append(str(statement))


def test_full_load_checks_isolation_and_rebuilds_mart():
    connection = FakeConn()
    load_frames(connection, {})
    joined = " ".join(connection.statements)
    assert "assert_tenant_isolation" in joined
    assert "rebuild_mart" in joined
    assert "refresh_kpis" not in joined
    assert "batch_ready" not in joined


def test_batch_ready_is_marked_after_dbt_build():
    from pipeline.load import mark_batch_ready

    connection = FakeConn()
    mark_batch_ready(connection)

    assert connection.statements == [
        "UPDATE app.load_state SET batch_ready = true, last_batch_at = now() WHERE id = 1",
    ]


def test_incremental_load_skips_deleting_missing_learning_activity():
    connection = FakeConn()
    finish_load(connection, {"learning_activity"}, frozenset({"learning_activity"}))
    joined = " ".join(connection.statements)
    assert "INSERT INTO" in joined
    assert "DELETE FROM" not in joined
