from shared.http.web import health_payload, permission_http_error


def test_health_payload_marks_a_missing_database_as_degraded():
    assert health_payload("analytics", False) == {
        "status": "degraded",
        "database": False,
        "service": "analytics",
    }


def test_permission_errors_keep_the_existing_status_codes():
    assert permission_http_error("tenant-required").status_code == 400
    assert permission_http_error("key-invalid").status_code == 401
    assert permission_http_error("key-tenant-mismatch").status_code == 403
