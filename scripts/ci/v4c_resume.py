#!/usr/bin/env python3
"""Dispatch exp1_v4_failure again to fill missing results, at most MAX_ATTEMPTS times in a chain.

A rerun starts with the one-call API test, so an empty balance ends the chain before any worker.
"""
import json
import os
import subprocess

MAX_ATTEMPTS = 2


def next_dispatch(config, seeds, run_id, ref):
    """The dispatch request for the next attempt, or None when the attempts are used up."""
    attempt = int(config.get("auto_attempt") or 0)
    if attempt >= MAX_ATTEMPTS:
        return None
    config = dict(config, prior_run_id=str(run_id), auto_attempt=str(attempt + 1))
    return {"ref": ref, "inputs": {"experiment": "exp1_v4_failure", "campaign_action": "run",
                                   "seeds": seeds, "advanced_config": json.dumps(config)}}


def main():
    env = os.environ
    body = next_dispatch(json.loads(env.get("CONFIG") or "{}"), env.get("SEEDS", ""),
                         env["GITHUB_RUN_ID"], env["GITHUB_REF_NAME"])
    if body is None:
        print(f"::error::Results are still missing after {MAX_ATTEMPTS} automatic reruns")
        raise SystemExit(1)
    subprocess.run(["gh", "api", "-X", "POST",
                    f"repos/{env['GITHUB_REPOSITORY']}/actions/workflows/ci_runner_repro.yml/dispatches",
                    "--input", "-"], input=json.dumps(body), text=True, check=True)
    print("Rerun started")


if __name__ == "__main__":
    main()
