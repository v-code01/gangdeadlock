"""Independent verification of the gangdeadlock findings, sharing no code with src or
analyze.py. Re-reads results/runs.jsonl and re-derives every prediction from the
recorded per-job counts with its own arithmetic:

  P1  multi_pod_deadlock: both gangs partial (< gang_size), all 4 GPUs held, zero
      gangs complete, at least one pod of each gang Pending, state stable.
  P2  atomic_fix: exactly one atomic gang Running, one Pending, one gang complete.
  P3  no_gang_primitive: no API resource type names a gang/podgroup/coscheduling/
      queue object.
  P4  waste_contrast: the multi-pod model holds more GPUs (4 > 3) and completes fewer
      gangs (0 < 1) than the atomic model, stranding all 4 GPUs vs 0.

Exit non-zero on mismatch.
"""
from __future__ import annotations

import json
import sys

GANG_TOKENS = ("gang", "podgroup", "coschedul", "queue")


def stranded(counts: dict[str, int], gang_size: int, gpu_per_pod: int) -> int:
    return sum(n * gpu_per_pod for n in counts.values() if n < gang_size)


def complete(counts: dict[str, int], gang_size: int) -> int:
    return sum(1 for n in counts.values() if n >= gang_size)


def main() -> int:
    r = {x["scenario"]: x for x in
         (json.loads(line) for line in open("results/runs.jsonl") if line.strip())}
    ok = True

    m = r["multi_pod_deadlock"]
    mc = {k: int(v) for k, v in m["running_per_job"].items()}
    gs = m["gang_size"]
    p1 = (len(mc) == 2 and all(n < gs for n in mc.values()) and sum(mc.values()) == 4
          and complete(mc, gs) == 0 and len(m["pending"]) >= 2 and m["stable"] is True)
    print(f"  [P1] gangs {mc} all partial (<{gs}), held={sum(mc.values())} (4), "
          f"complete={complete(mc, gs)} (0), pending={m['pending']}, stable={m['stable']} = {p1}")
    ok = ok and p1

    a = r["atomic_fix"]
    ac = {k: int(v) for k, v in a["running_per_job"].items()}
    p2 = (complete(ac, 1) == 1 and len(a["pending"]) == 1 and sum(ac.values()) == 1)
    print(f"  [P2] atomic running {ac} complete={complete(ac, 1)} (1), "
          f"pending={a['pending']} (1) = {p2}")
    ok = ok and p2

    p = r["no_gang_primitive"]
    gangs = [nm for nm in p["api_type_names"] if any(t in nm.lower() for t in GANG_TOKENS)]
    p3 = len(gangs) == 0 and p["api_type_count"] > 0
    print(f"  [P3] {p['api_type_count']} API types, gang types={gangs} (none) = {p3}")
    ok = ok and p3

    multi_str = stranded(mc, gs, m["gpu_per_pod"])
    atom_str = stranded(ac, 1, a["gpu_per_pod"])
    multi_held = sum(mc.values()) * m["gpu_per_pod"]
    atom_held = sum(ac.values()) * a["gpu_per_pod"]
    p4 = (multi_held > atom_held and complete(mc, gs) < complete(ac, 1)
          and multi_str == 4 and atom_str == 0)
    print(f"  [P4] multi held={multi_held} stranded={multi_str} gangs={complete(mc, gs)} | "
          f"atomic held={atom_held} stranded={atom_str} gangs={complete(ac, 1)} = {p4}")
    ok = ok and p4

    if ok:
        print("VERIFY OK: the default scheduler deadlocks two multi-pod GPU gangs (each stuck "
              "at 2/3, all 4 GPUs held, zero gangs runnable, stable); one atomic 3-GPU pod per "
              "job instead runs one gang and cleanly queues the other; no gang-scheduling API "
              "type exists; and gang-blindness holds more GPUs (4 vs 3) to complete fewer gangs "
              "(0 vs 1), stranding all 4 - recomputed independently.")
        return 0
    print("VERIFY FAILED", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
