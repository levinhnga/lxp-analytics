from pipeline.extracted import Extracted


def test_extracted_starts_empty():
    extracted = Extracted()
    assert extracted.users == []
    assert extracted.tenants == []
