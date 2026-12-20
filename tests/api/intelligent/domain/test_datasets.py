import pytest

from api.intelligent.domain.datasets import QUERIES, read_named_dataset
from tests.conftest import TENANT


def test_dataset_tool_rejects_unknown_names():
    def reader(statement, tenant_id, limit):
        assert tenant_id == TENANT
        assert "tenant_id" in statement
        return [{"active_learners": 3}]

    assert read_named_dataset(reader, TENANT, "kpi.active_learners", 10) == [{"active_learners": 3}]
    with pytest.raises(PermissionError):
        read_named_dataset(reader, TENANT, "raw.users", 10)


def test_named_queries_stay_on_mart_and_kpi():
    for name, statement in QUERIES.items():
        assert name.startswith(("mart.", "kpi."))
        assert "tenant_id" in statement
        assert "email" not in statement.lower()
        assert "raw." not in statement
