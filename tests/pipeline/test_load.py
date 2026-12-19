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


def test_full_load_checks_isolation_and_marks_the_batch_ready():
    connection = FakeConn()
    load_frames(connection, {})
    joined = " ".join(connection.statements)
    assert "assert_tenant_isolation" in joined
    assert "rebuild_mart" in joined
    assert "refresh_kpis" in joined
    assert "batch_ready" in joined


def test_incremental_load_skips_deleting_missing_learning_activity():
    connection = FakeConn()
    finish_load(connection, {"learning_activity"}, frozenset({"learning_activity"}))
    joined = " ".join(connection.statements)
    assert "INSERT INTO" in joined
    assert "DELETE FROM" not in joined
