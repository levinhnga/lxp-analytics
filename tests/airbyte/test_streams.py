import pytest

from airbyte.streams import STREAMS, assert_streams_are_safe, source_streams


def test_airbyte_streams_omit_private_columns():
    assert_streams_are_safe()
    names = {stream["name"] for stream in STREAMS}
    assert "PromptLogs" in names
    prompt = next(stream for stream in STREAMS if stream["name"] == "PromptLogs")
    assert prompt["columns"] == ["Id", "TenantId", "UserId", "PromptSectionId"]
    users = next(stream for stream in STREAMS if stream["name"] == "AppUsers")
    assert "Email" not in users["columns"]


@pytest.mark.parametrize(("identity_tables", "name"), [("aspnet", "AspNetUsers"), ("app", "AppUsers")])
def test_source_stream_matches_identity_schema(identity_tables, name):
    streams = source_streams(identity_tables)
    assert name in {stream["name"] for stream in streams}
    assert_streams_are_safe(streams)


def test_source_stream_rejects_unknown_identity_schema():
    with pytest.raises(ValueError, match="LXP_IDENTITY_TABLES"):
        source_streams("unknown")
