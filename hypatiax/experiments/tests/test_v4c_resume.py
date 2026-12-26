"""Automatic reruns of exp1_v4_failure are limited and reuse saved replies."""
import json

from scripts.ci.v4c_resume import next_dispatch


def test_attempts_are_limited():
    config = {"v4c_set": "full", "v4c_shards": "10"}
    for attempt, run_id in ((1, 11), (2, 22)):
        body = next_dispatch(config, "42,99", run_id, "master")
        config = json.loads(body["inputs"]["advanced_config"])
        assert config["prior_run_id"] == str(run_id) and config["auto_attempt"] == str(attempt)
        assert config["v4c_shards"] == "10" and body["inputs"]["seeds"] == "42,99"
    assert next_dispatch(config, "42,99", 33, "master") is None
