"""Atomic cross-run LLM budget reservations stored on a GitHub branch.

Each request reserves its conservative worst-case estimate before provider
dispatch. Reservations are append-only and never refunded: uncertain transport
failures therefore cannot release budget that may already have been billed.
Concurrent writers use Git's non-fast-forward ref update as compare-and-swap.
"""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal, ROUND_CEILING


class LedgerError(RuntimeError):
    """The shared ledger could not be read or updated safely."""


class AggregateBudgetExceeded(LedgerError):
    """The reservation would exceed the pilot-wide aggregate cap."""


class GitHubRefBudgetLedger:
    def __init__(self, repository: str, branch: str, token: str, scope_key: str,
                 *, api_url: str = "https://api.github.com", retries: int = 12,
                 request=None):
        for value, label in ((repository, "repository"), (branch, "branch"),
                             (token, "token"), (scope_key, "scope_key")):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{label} is required")
        self.repository = repository
        self.branch = branch
        self.token = token
        self.scope_key = scope_key
        self.api_url = api_url.rstrip("/")
        if not isinstance(retries, int) or retries < 1:
            raise ValueError("retries must be a positive integer")
        self.retries = retries
        self._request_override = request
        self.path = ".pilot-budget-" + urllib.parse.quote(scope_key, safe="") + ".jsonl"

    @staticmethod
    def _units(amount: float) -> int:
        value = Decimal(str(amount))
        if not value.is_finite() or value < 0:
            raise ValueError("reservation amount must be finite and non-negative")
        return int((value * Decimal(100_000_000)).to_integral_value(rounding=ROUND_CEILING))

    def _request(self, method: str, path: str, payload=None):
        if self._request_override is not None:
            return self._request_override(method, path, payload)
        url = self.api_url + path
        data = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
        req = urllib.request.Request(
            url, data=data, method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": "Bearer " + self.token,
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
                "User-Agent": "HypatiaX-pilot-budget-ledger",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:500]
            if exc.code in (409, 422):
                raise _RefConflict(body) from exc
            raise LedgerError(f"GitHub ledger API {exc.code}: {body}") from exc
        except Exception as exc:
            raise LedgerError(f"GitHub ledger API request failed: {type(exc).__name__}: {exc}") from exc

    def _api(self, suffix: str) -> str:
        return f"/repos/{self.repository}" + suffix

    def _read_head_and_events(self):
        ref = self._request("GET", self._api(
            "/git/ref/heads/" + urllib.parse.quote(self.branch, safe="/")
        ))
        head = ref["object"]["sha"]
        commit = self._request("GET", self._api("/git/commits/" + head))
        tree = self._request("GET", self._api("/git/trees/" + commit["tree"]["sha"]))
        entry = next((item for item in tree.get("tree", []) if item.get("path") == self.path), None)
        if entry is None:
            return head, []
        blob = self._request("GET", self._api("/git/blobs/" + entry["sha"]))
        if blob.get("encoding") != "base64":
            raise LedgerError("ledger blob was not returned as base64")
        raw = base64.b64decode(blob["content"]).decode("utf-8")
        events = []
        for line_no, line in enumerate(raw.splitlines(), 1):
            try:
                event = json.loads(line)
                units = event["reserved_nano_usd"]
                if not isinstance(units, int) or units < 0:
                    raise ValueError("invalid reservation amount")
                if event.get("scope_key") != self.scope_key:
                    raise ValueError("scope mismatch")
                events.append(event)
            except Exception as exc:
                raise LedgerError(f"corrupt shared ledger at line {line_no}: {exc}") from exc
        return head, events

    def total_reserved_usd(self) -> float:
        _, events = self._read_head_and_events()
        return sum(e["reserved_nano_usd"] for e in events) / 100_000_000

    def reserve(self, amount_usd: float, aggregate_cap_usd: float,
                reservation_id: str) -> float:
        amount = self._units(amount_usd)
        cap = self._units(aggregate_cap_usd)
        if cap <= 0:
            raise ValueError("aggregate cap must be positive")
        if not isinstance(reservation_id, str) or not reservation_id:
            raise ValueError("reservation_id is required")
        for _ in range(self.retries):
            head, events = self._read_head_and_events()
            prior = next((e for e in events if e.get("reservation_id") == reservation_id), None)
            if prior is not None:
                if prior["reserved_nano_usd"] != amount:
                    raise LedgerError("reservation_id was reused with a different amount")
                return sum(e["reserved_nano_usd"] for e in events) / 100_000_000
            current = sum(e["reserved_nano_usd"] for e in events)
            if current + amount > cap:
                raise AggregateBudgetExceeded(
                    f"pilot aggregate cap reached: reserved ${current / 1e8:.8f} "
                    f"of ${cap / 1e8:.8f}; request reservation ${amount / 1e8:.8f} denied"
                )
            event = {
                "scope_key": self.scope_key,
                "reservation_id": reservation_id,
                "reserved_nano_usd": amount,
                "created_unix": int(time.time()),
            }
            raw = "".join(json.dumps(e, sort_keys=True, separators=(",", ":")) + "\n"
                          for e in events) + json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n"
            blob = self._request("POST", self._api("/git/blobs"), {
                "content": raw, "encoding": "utf-8",
            })
            tree = self._request("POST", self._api("/git/trees"), {
                "base_tree": self._tree_sha(head),
                "tree": [{"path": self.path, "mode": "100644", "type": "blob",
                          "sha": blob["sha"]}],
            })
            commit = self._request("POST", self._api("/git/commits"), {
                "message": "budget: reserve pilot provider spend",
                "tree": tree["sha"], "parents": [head],
            })
            try:
                self._request("PATCH", self._api(
                    "/git/refs/heads/" + urllib.parse.quote(self.branch, safe="/")
                ), {"sha": commit["sha"], "force": False})
                return (current + amount) / 100_000_000
            except _RefConflict:
                continue
        raise LedgerError("could not commit budget reservation after concurrent ledger updates")

    def _tree_sha(self, commit_sha: str) -> str:
        commit = self._request("GET", self._api("/git/commits/" + commit_sha))
        return commit["tree"]["sha"]


class _RefConflict(Exception):
    pass
