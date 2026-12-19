from worker.queue import ValkeyQueue


class FakeClient:
    def __init__(self):
        self.values = {}
        self.jobs = []

    def set(self, key, value, nx=False):
        if nx and key in self.values:
            return False
        self.values[key] = value
        return True

    def lpush(self, key, value):
        self.jobs.insert(0, value)

    def brpop(self, keys, timeout=5):
        if not self.jobs:
            return None
        return (keys[0], self.jobs.pop())


def queue():
    item = ValkeyQueue.__new__(ValkeyQueue)
    item.client = FakeClient()
    return item


def test_enqueue_dedupes_and_pop_returns_the_job():
    jobs = queue()
    assert jobs.enqueue({"type": "batch"}, "once") is True
    assert jobs.enqueue({"type": "batch"}, "once") is False
    assert jobs.pop() == {"type": "batch"}
    assert jobs.pop() is None
