"""Analyze results/runs.jsonl: the four gangdeadlock probes. Writes
bench_results/frontier.md."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load() -> dict[str, dict[str, Any]]:
    path = Path(__file__).resolve().parent.parent / "results" / "runs.jsonl"
    return {r["scenario"]: r for r in (json.loads(x) for x in open(path) if x.strip())}


def main() -> int:
    r = load()
    m = r["multi_pod_deadlock"]
    a = r["atomic_fix"]
    p = r["no_gang_primitive"]
    w = r["waste_contrast"]

    lines = [
        "# gangdeadlock frontier (regenerate with tools/analyze.py)",
        "#",
        "# Four probes on a G=4 fake-GPU node. Exact API-state counts.",
        "",
        f"multi_pod_deadlock running_per_job {m['running_per_job']} pending {m['pending']} "
        f"stable {m['stable']} fully_scheduled_gangs {m['fully_scheduled']} "
        f"gpus_held {m['gpus_held']}",
        f"atomic_fix running_per_job {a['running_per_job']} pending {a['pending']} "
        f"fully_scheduled_gangs {a['fully_scheduled']} gpus_held {a['gpus_held']}",
        f"no_gang_primitive api_type_rows {p['api_type_count']} "
        f"gang_types {len(p['gang_type_hits'])} {p['gang_type_hits']}",
        f"waste_contrast multi_stranded {w['multi_gpus_stranded']} "
        f"multi_gangs {w['multi_gangs_scheduled']} multi_held {w['multi_gpus_held']} "
        f"atomic_stranded {w['atomic_gpus_stranded']} "
        f"atomic_gangs {w['atomic_gangs_scheduled']} atomic_held {w['atomic_gpus_held']}",
    ]

    out = Path(__file__).resolve().parent.parent / "bench_results" / "frontier.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
