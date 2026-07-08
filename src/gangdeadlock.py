"""Pure helpers for the gangdeadlock study: count Running pods per gang (job label),
detect fully-scheduled gangs, compute GPUs stranded in incomplete gangs, compare
Running-set stability, and match gang-scheduling API resource types. No I/O."""
from __future__ import annotations

from typing import Any


def running_by_job(pods: list[dict[str, Any]]) -> dict[str, int]:
    """Number of Running pods per `job` label."""
    counts: dict[str, int] = {}
    for p in pods:
        if p.get("status", {}).get("phase") != "Running":
            continue
        job = p.get("metadata", {}).get("labels", {}).get("job")
        if job is not None:
            counts[job] = counts.get(job, 0) + 1
    return counts


def fully_scheduled_gangs(running_per_job: dict[str, int], gang_size: int) -> int:
    """Number of gangs whose Running-pod count has reached gang_size."""
    return sum(1 for n in running_per_job.values() if n >= gang_size)


def stranded_gpus(running_per_job: dict[str, int], gang_size: int, gpu_per_pod: int) -> int:
    """GPUs held by INCOMPLETE gangs (running < gang_size). Those pods occupy GPUs
    but their gang can never run, so the GPUs are stranded."""
    return sum(n * gpu_per_pod for n in running_per_job.values() if n < gang_size)


def is_stable(before: list[str], after: list[str]) -> bool:
    """Whether the Running-pod name set is unchanged across a re-check."""
    return set(before) == set(after)


def gang_type_hits(api_lines: list[str], tokens: list[str]) -> list[str]:
    """`kubectl api-resources` lines whose resource NAME (first field) matches a
    gang-scheduling token."""
    hits: list[str] = []
    for line in api_lines:
        parts = line.split()
        if parts and any(tok in parts[0].lower() for tok in tokens):
            hits.append(line)
    return hits
