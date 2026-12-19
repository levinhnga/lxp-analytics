from worker.outbox_poll import poll_outbox


def test_outbox_poll_stays_idle_without_connections(settings):
    assert poll_outbox(settings) == 0
