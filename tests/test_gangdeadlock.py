import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import gangdeadlock as g


def _pod(name: str, job: str, phase: str) -> dict[str, object]:
    return {"metadata": {"name": name, "labels": {"job": job}},
            "status": {"phase": phase}}


def test_running_by_job() -> None:
    pods = [_pod("a1", "a", "Running"), _pod("a2", "a", "Running"),
            _pod("a3", "a", "Pending"), _pod("b1", "b", "Running")]
    assert g.running_by_job(pods) == {"a": 2, "b": 1}


def test_fully_scheduled_gangs() -> None:
    assert g.fully_scheduled_gangs({"a": 2, "b": 2}, 3) == 0
    assert g.fully_scheduled_gangs({"a": 3, "b": 1}, 3) == 1
    assert g.fully_scheduled_gangs({"a": 1}, 1) == 1


def test_stranded_gpus_multipod() -> None:
    # two gangs of 3, each 2/3 running, 1 GPU/pod -> 4 GPUs stranded in incomplete gangs
    assert g.stranded_gpus({"a": 2, "b": 2}, 3, 1) == 4


def test_stranded_gpus_atomic() -> None:
    # atomic: gang size 1 pod of 3 GPUs; one complete (running=1), other absent
    assert g.stranded_gpus({"a": 1}, 1, 3) == 0


def test_stranded_gpus_partial_atomic() -> None:
    # a hypothetical incomplete atomic gang (running 0 of 1) strands 0 held GPUs
    assert g.stranded_gpus({"a": 1, "b": 0}, 1, 3) == 0


def test_is_stable() -> None:
    assert g.is_stable(["a1", "b1"], ["b1", "a1"]) is True
    assert g.is_stable(["a1", "b1"], ["a1"]) is False


def test_gang_type_hits() -> None:
    lines = [
        "pods            po   v1                 true   Pod",
        "podgroups       pg   scheduling.x/v1    true   PodGroup",
    ]
    hits = g.gang_type_hits(lines, ["gang", "podgroup", "coschedul", "queue"])
    assert any("podgroups" in h for h in hits)
    assert len(hits) == 1
