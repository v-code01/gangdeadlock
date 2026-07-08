"""Drive a real Kubernetes cluster to show the default scheduler deadlocks two
competing multi-pod GPU gangs, that one atomic multi-GPU pod per job escapes the
deadlock, that no gang-scheduling primitive exists, and that gang-blindness strands
GPUs. Advertises a fake integer GPU resource and records exact API-state counts.
Writes results/runs.jsonl.

kubectl uses the current context/namespace; nothing operating-environment-specific
is in this file.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import gangdeadlock as g  # noqa: E402

GPU = "example.com/gpu"
NODE = "minikube"
G = 4
GANG = 3          # pods per gang in the multi-pod model
GANG_TOKENS = ["gang", "podgroup", "coschedul", "queue"]
ROOT = Path(__file__).resolve().parent.parent


def kubectl(args: list[str], stdin: str | None = None, timeout: int = 60,
            check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["kubectl", *args], input=stdin, capture_output=True,
                          text=True, timeout=timeout, check=check)


def pod_yaml(name: str, job: str, gpus: int) -> str:
    return (
        f"apiVersion: v1\nkind: Pod\nmetadata:\n  name: {name}\n"
        f"  labels: {{app: gd, job: \"{job}\"}}\nspec:\n  containers:\n  - name: c\n"
        f"    image: registry.k8s.io/pause:3.9\n    resources:\n"
        f"      requests: {{{GPU}: \"{gpus}\"}}\n      limits: {{{GPU}: \"{gpus}\"}}\n")


def pods() -> list[dict[str, Any]]:
    items = kubectl(["get", "pods", "-l", "app=gd", "-o", "json"]).stdout
    obj: dict[str, Any] = json.loads(items)
    return list(obj.get("items", []))


def phase(name: str) -> str:
    p = kubectl(["get", "pod", name, "-o", "jsonpath={.status.phase}"], check=False)
    return p.stdout.strip() if p.returncode == 0 else "Gone"


def wait_running(name: str, timeout: int = 25) -> None:
    for _ in range(timeout):
        if phase(name) == "Running":
            return
        time.sleep(1)


def names_in_phase(want: str) -> list[str]:
    return [p["metadata"]["name"] for p in pods()
            if p.get("status", {}).get("phase") == want]


def clean() -> None:
    kubectl(["delete", "pods", "-l", "app=gd", "--wait=true", "--timeout=60s"],
            timeout=90, check=False)
    for _ in range(30):
        if not names_in_phase("Running"):
            break
        time.sleep(1)


def main() -> int:
    kubectl(["patch", "node", NODE, "--subresource=status", "--type=json",
             "-p", f'[{{"op":"add","path":"/status/capacity/example.com~1gpu","value":"{G}"}}]'])
    rows: list[dict[str, Any]] = []

    # --- P1: multi-pod gangs deadlock ---
    clean()
    # interleave create-and-wait so the pool splits evenly (2/2), then the last pod
    # of each gang is left Pending.
    for name, job in [("a1", "a"), ("b1", "b"), ("a2", "a"), ("b2", "b")]:
        kubectl(["create", "-f", "-"], stdin=pod_yaml(name, job, 1))
        wait_running(name)
    kubectl(["create", "-f", "-"], stdin=pod_yaml("a3", "a", 1))
    kubectl(["create", "-f", "-"], stdin=pod_yaml("b3", "b", 1))
    time.sleep(6)
    run_before = names_in_phase("Running")
    per_job = g.running_by_job(pods())
    pend = names_in_phase("Pending")
    time.sleep(6)
    run_after = names_in_phase("Running")
    rows.append({"scenario": "multi_pod_deadlock", "gang_size": GANG, "gpu_per_pod": 1,
                 "running_per_job": per_job, "pending": pend,
                 "stable": g.is_stable(run_before, run_after),
                 "fully_scheduled": g.fully_scheduled_gangs(per_job, GANG),
                 "gpus_held": sum(per_job.values())})
    print(f"  P1 multi_pod_deadlock: running_per_job={per_job} pending={pend} "
          f"stable={rows[-1]['stable']} fully_scheduled={rows[-1]['fully_scheduled']}")
    clean()

    # --- P2: atomic pods make progress ---
    kubectl(["create", "-f", "-"], stdin=pod_yaml("ja", "a", GANG))
    wait_running("ja")
    kubectl(["create", "-f", "-"], stdin=pod_yaml("jb", "b", GANG))
    time.sleep(6)
    atomic_per_job = g.running_by_job(pods())
    rows.append({"scenario": "atomic_fix", "gang_size": 1, "gpu_per_pod": GANG,
                 "running_per_job": atomic_per_job,
                 "running_job": [j for j, n in atomic_per_job.items() if n >= 1],
                 "pending": names_in_phase("Pending"),
                 "fully_scheduled": g.fully_scheduled_gangs(atomic_per_job, 1),
                 "gpus_held": sum(n * GANG for n in atomic_per_job.values())})
    print(f"  P2 atomic_fix: running_per_job={atomic_per_job} "
          f"pending={rows[-1]['pending']} fully_scheduled={rows[-1]['fully_scheduled']}")
    clean()

    # --- P3: no gang primitive ---
    api_lines = kubectl(["api-resources", "--no-headers"], check=False).stdout.splitlines()
    gang_hits = g.gang_type_hits(api_lines, GANG_TOKENS)
    rows.append({"scenario": "no_gang_primitive", "api_type_count": len(api_lines),
                 "api_type_names": [ln.split()[0] for ln in api_lines if ln.split()],
                 "gang_type_hits": [h.split()[0] for h in gang_hits]})
    print(f"  P3 no_gang_primitive: {len(api_lines)} api types, "
          f"gang types={[h.split()[0] for h in gang_hits]}")

    # --- P4: waste contrast (computed from P1/P2 recorded counts) ---
    m = rows[0]
    a = rows[1]
    multi_stranded = g.stranded_gpus(m["running_per_job"], GANG, 1)
    atomic_stranded = g.stranded_gpus(a["running_per_job"], 1, GANG)
    rows.append({"scenario": "waste_contrast",
                 "multi_gpus_stranded": multi_stranded,
                 "multi_gangs_scheduled": m["fully_scheduled"],
                 "atomic_gpus_stranded": atomic_stranded,
                 "atomic_gangs_scheduled": a["fully_scheduled"],
                 "multi_gpus_held": m["gpus_held"], "atomic_gpus_held": a["gpus_held"]})
    print(f"  P4 waste_contrast: multi stranded={multi_stranded}/held={m['gpus_held']} "
          f"gangs={m['fully_scheduled']} | atomic stranded={atomic_stranded}/"
          f"held={a['gpus_held']} gangs={a['fully_scheduled']}")

    out = ROOT / "results" / "runs.jsonl"
    with open(out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"wrote {len(rows)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
