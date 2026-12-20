from pipeline.landing import _source_rows


def test_landing_rows_map_safe_user_columns():
    rows = _source_rows(
        "users",
        {
            "AppUsers": [
                {
                    "id": "11111111-1111-1111-1111-111111111111",
                    "tenantid": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                    "timezone": "Europe/Paris",
                    "isactive": True,
                    "isdelete": False,
                    "isanonymous": False,
                    "createddate": None,
                    "lastlogin": None,
                }
            ]
        },
    )
    assert rows[0]["user_id"] == "11111111-1111-1111-1111-111111111111"
    assert "email" not in rows[0]


def test_prompt_counts_are_aggregated_without_prompt_text():
    rows = _source_rows(
        "prompt_counts",
        {
            "PromptLogs": [
                {
                    "id": 1,
                    "tenantid": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                    "userid": "11111111-1111-1111-1111-111111111111",
                    "promptsectionid": 4,
                },
                {
                    "id": 2,
                    "tenantid": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                    "userid": "11111111-1111-1111-1111-111111111111",
                    "promptsectionid": 4,
                },
            ]
        },
    )
    assert rows == [
        {
            "tenant_id": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
            "user_id": "11111111-1111-1111-1111-111111111111",
            "prompt_section_id": 4,
            "request_count": 2,
        }
    ]
