"""Build the literature failure dataset (CSV + JSON) from the transcribed rows.

Every row is a published result where an LLM-, NN- or PySR-generated formula has
far-region / OOD R^2 (reported, or derived from NMSE) below 0.95.  Nothing is
estimated: numbers are as printed in the cited table.  Derived R^2 = 1 - NMSE is
given ONLY where NMSE is variance-normalised AND flagged as derived.

usage: python scripts/analysis/build_literature_failure_dataset.py OLD_ROWS.csv OUTDIR
"""
import csv, json, re, sys
from pathlib import Path

REF = {
    "Fall & Gaba": "fall2026ddep", "de Franca": "defranca2023gecco",
    "A-SR": "asr2026", "Machine Collective": "mci2026", "Merler": "merler2024icsr",
    "Xu et al.": "xu2021extrapolate", "SysBio-SR": "rao2026sysbiosr", "Neural Compiler": "neuralcompiler2026",
    "Phase Transitions": "phasetransitions2026",
}
COLS = ["id", "tier", "method_family", "method", "source_paper", "ref_key", "source_url",
        "target_or_task", "train_region", "far_region", "metric", "reported_value",
        "r2_far_numeric", "r2_basis", "below_0.95", "aggregation", "verification", "notes"]

LLMSR = ("Shojaee et al., LLM-SR (arXiv 2404.18400), Table 1", "shojaee2024llmsr",
         "https://arxiv.org/abs/2404.18400")


def ref_for(paper):
    for k, v in REF.items():
        if k in paper:
            return v
    return ""


def numeric(row):
    m = re.search(r"mean OOD R2-score (-?\d+\.\d+)", row["reported_value"])
    if m:
        return float(m.group(1)), "reported"
    if row["metric"].startswith("far R2"):
        m = re.search(r"median (-?\d+\.\d+)", row["reported_value"]) or \
            re.fullmatch(r"\s*(-?\d+\.\d+)\s*", row["reported_value"])
        if m:
            return float(m.group(1)), "reported"
    return "", "not_available"


def old_rows(path):
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        v, basis = numeric(r)
        r["r2_far_numeric"], r["r2_basis"] = v, basis
        r["ref_key"] = r.get("ref_key") or ref_for(r["source_paper"])
        if r["id"].startswith("B01"):   # A-SR Table 10 now read in full text
            r["verification"] = "transcribed from fetched full text (Table 10); NMSE definition not stated on the page"
            r["below_0.95"] = "unknown (NMSE normalisation not stated)"
            r["notes"] = "Qwen3-4B-Instruct-2507 backbone; domain-average OOD NMSE; not converted to R2"
        if r["id"].startswith("D0"):   # re-checked against the paper (Table 2; noise rows from Table 9)
            r["verification"] = "re-checked against fetched full text (Table 2)" if r["id"] in ("D01-PySR", "D02-LLM-SR", "D03-ODEFormer") \
                else "re-checked against fetched full text (Table 9 fragment; column headers garbled, read as OOD R2/Acc.@.90 because KineSelect and SISR values agree with the text)"
        out.append(r)
    return out


def new_rows():
    rows = []
    # LLM-SR Table 1: OOD NMSE. Derived R2 = 1 - NMSE ASSUMING variance-normalised NMSE
    # (LLM-SRBench, arXiv 2504.10415, defines NMSE that way; the LLM-SR page fetched gives no formula).
    t1 = [  # (id, family, method, task, id_nmse, ood_nmse)
        ("E01", "PySR", "PySR", "Oscillation 1", 0.0009, 0.3106),
        ("E02", "PySR", "PySR", "E. coli growth", 0.0376, 1.0141),
        ("E03", "PySR", "PySR", "Stress-strain", 0.0331, 0.1304),
        ("E04", "LLM", "LLM-SR (Mixtral)", "Stress-strain", 0.0162, 0.0946),
        ("E05", "LLM", "LLM-SR (GPT-3.5)", "Stress-strain", 0.0210, 0.0516),
        ("E06", "NN-guided SR", "DSR (RNN policy)", "Oscillation 1", 0.0087, 0.2454),
        ("E07", "NN-guided SR", "DSR (RNN policy)", "Oscillation 2", 0.0580, 0.1945),
        ("E08", "NN-guided SR", "DSR (RNN policy)", "E. coli growth", 0.9451, 2.4291),
        ("E09", "NN-guided SR", "DSR (RNN policy)", "Stress-strain", 0.3326, 1.108),
        ("E10", "NN-guided SR", "uDSR (RNN policy)", "E. coli growth", 0.3322, 5.4584),
        ("E11", "NN-guided SR", "uDSR (RNN policy)", "Stress-strain", 0.0502, 0.1761),
    ]
    for id_, fam, m, task, idn, oodn in t1:
        r2 = round(1 - oodn, 4)
        rows.append(dict(id=id_, tier="B", method_family=fam, method=m,
            source_paper=LLMSR[0], ref_key=LLMSR[1], source_url=LLMSR[2],
            target_or_task=task, train_region="in-distribution range", far_region="held-out OOD range",
            metric="OOD NMSE (R2 not reported)", reported_value=f"OOD NMSE {oodn}; ID NMSE {idn}",
            r2_far_numeric=r2, r2_basis="derived: 1 - NMSE, valid only if NMSE is variance-normalised",
            **{"below_0.95": "yes if variance-normalised"}, aggregation="single table entry",
            verification="transcribed from fetched page (Table 1); NMSE formula not printed there",
            notes="Rows with OOD NMSE <= 0.05 (R2 >= 0.95) are not listed. DSR/uDSR use a recurrent "
                  "neural policy to generate formulas; they are NN-guided SR, not an MLP regressor."))
    return rows


def main(old_csv, outdir):
    rows = old_rows(old_csv) + new_rows()
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "literature_failure_dataset.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    (out / "literature_failure_dataset.json").write_text(
        json.dumps([{c: r.get(c, "") for c in COLS} for r in rows], indent=1, ensure_ascii=False))
    print(len(rows), "rows")


if __name__ == "__main__":
    main(*sys.argv[1:3])
