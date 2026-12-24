import json

from hypatiax.experiments.benchmarks import exp1_failure_benchmark as fb


def test_merge_finds_chunks_in_artifact_subfolders(monkeypatch, tmp_path):
    monkeypatch.setattr(fb, "load_cases", lambda strata=None: (None, [("A",)]))
    monkeypatch.setattr(fb, "summarize", lambda records: {})
    chunks = tmp_path / "in" / "defi_failure_v3c" / "chunks"
    chunks.mkdir(parents=True)
    (chunks / fb.chunk_name("v3c", 42, 0)).write_text(json.dumps({"records": [{"equation_id": "A"}]}))

    report = fb.merge("v3c", tmp_path / "in", tmp_path / "out", seeds=(42,))

    assert report["all_complete"]
    assert report["seeds"]["42"]["chunk_files"] == 1
    assert (tmp_path / "out" / fb.result_name("v3c", 42)).is_file()
