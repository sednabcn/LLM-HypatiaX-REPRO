import threading

import pytest

from hypatiax.core.github_ref_budget_ledger import (
    AggregateBudgetExceeded, GitHubRefBudgetLedger,
)


class FakeGitHub:
    """Small Git-data API model with non-fast-forward compare-and-swap refs."""
    def __init__(self):
        self.lock = threading.Lock()
        self.head = "c0"
        self.commits = {"c0": {"tree": {"sha": "t0"}}}
        self.trees = {"t0": []}
        self.blobs = {}
        self.next_id = 0

    def __call__(self, method, path, payload):
        with self.lock:
            if path.endswith("/git/ref/heads/pilot-ledger") and method == "GET":
                return {"object": {"sha": self.head}}
            if "/git/commits/" in path and method == "GET":
                return self.commits[path.rsplit("/", 1)[1]]
            if "/git/trees/" in path and method == "GET":
                return {"tree": self.trees[path.rsplit("/", 1)[1]]}
            if "/git/blobs/" in path and method == "GET":
                import base64
                value = self.blobs[path.rsplit("/", 1)[1]]
                return {"encoding": "base64", "content": base64.b64encode(value.encode()).decode()}
            if path.endswith("/git/blobs") and method == "POST":
                self.next_id += 1
                key = f"b{self.next_id}"
                self.blobs[key] = payload["content"]
                return {"sha": key}
            if path.endswith("/git/trees") and method == "POST":
                self.next_id += 1
                key = f"t{self.next_id}"
                base = list(self.trees[payload["base_tree"]])
                for item in payload["tree"]:
                    base = [x for x in base if x["path"] != item["path"]]
                    base.append(item)
                self.trees[key] = base
                return {"sha": key}
            if path.endswith("/git/commits") and method == "POST":
                self.next_id += 1
                key = f"c{self.next_id}"
                self.commits[key] = {"tree": {"sha": payload["tree"]}, "parent": payload["parents"][0]}
                self.pending_parent = payload["parents"][0]
                return {"sha": key}
            if path.endswith("/git/refs/heads/pilot-ledger") and method == "PATCH":
                if payload["force"] is not False or self.head != self.commits[payload["sha"]]["parent"]:
                    from hypatiax.core.github_ref_budget_ledger import _RefConflict
                    raise _RefConflict("non-fast-forward")
                self.head = payload["sha"]
                return {"object": {"sha": self.head}}
        raise AssertionError((method, path, payload))


def ledger(fake):
    return GitHubRefBudgetLedger("owner/repo", "pilot-ledger", "token", "pilot-1",
                                 request=fake, retries=20)


def test_reservation_is_durable_and_idempotent():
    fake = FakeGitHub()
    store = ledger(fake)
    assert store.reserve(0.25, 1.0, "request-1") == pytest.approx(0.25)
    assert store.reserve(0.25, 1.0, "request-1") == pytest.approx(0.25)
    assert store.total_reserved_usd() == pytest.approx(0.25)


def test_aggregate_cap_blocks_before_provider_dispatch():
    store = ledger(FakeGitHub())
    store.reserve(0.75, 1.0, "request-1")
    with pytest.raises(AggregateBudgetExceeded):
        store.reserve(0.30, 1.0, "request-2")
    assert store.total_reserved_usd() == pytest.approx(0.75)


def test_concurrent_reservations_cannot_oversubscribe_cap():
    fake = FakeGitHub()
    stores = [ledger(fake), ledger(fake)]
    results = []
    def reserve(index):
        try:
            results.append(stores[index].reserve(0.70, 1.0, f"request-{index}"))
        except AggregateBudgetExceeded:
            results.append("blocked")
    threads = [threading.Thread(target=reserve, args=(i,)) for i in range(2)]
    for thread in threads: thread.start()
    for thread in threads: thread.join()
    assert results.count("blocked") == 1
    assert fake and stores[0].total_reserved_usd() == pytest.approx(0.70)



def test_reused_reservation_id_with_different_amount_is_rejected():
    from hypatiax.core.github_ref_budget_ledger import LedgerError
    store = ledger(FakeGitHub())
    store.reserve(0.25, 1.0, "stable-id")
    with pytest.raises(LedgerError, match="different amount"):
        store.reserve(0.30, 1.0, "stable-id")
