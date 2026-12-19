from worker.notify import notify_refresh


def test_notify_skips_when_there_are_no_tenants(settings):
    notify_refresh(settings, [])
