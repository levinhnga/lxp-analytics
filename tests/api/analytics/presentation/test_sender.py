from api.analytics.presentation.sender import post_webhook


def test_webhook_sender_is_callable():
    assert callable(post_webhook)
