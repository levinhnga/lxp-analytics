from airbyte.streams import STREAMS, assert_streams_are_safe


def test_airbyte_streams_omit_private_columns():
    assert_streams_are_safe()
    names = {stream["name"] for stream in STREAMS}
    assert "PromptLogs" in names
    prompt = next(stream for stream in STREAMS if stream["name"] == "PromptLogs")
    assert prompt["columns"] == ["Id", "TenantId", "UserId", "PromptSectionId"]
    users = next(stream for stream in STREAMS if stream["name"] == "AppUsers")
    assert "Email" not in users["columns"]
