from api.intelligent.infrastructure.documents import search_documents
from tests.conftest import TENANT


def test_empty_dsn_returns_no_documents():
    assert search_documents("", TENANT, None, 5) == []
