# Pre-ship review: gangdeadlock

Reviewed against PREREG.md and the factory rigor bar before publish.

## Findings (all held)

- **P1** multi_pod_deadlock: two 3-pod gangs (1 GPU/pod) created interleaved split the
  pool 2/2 -- each gang has 2 of 3 pods Running, the third Pending -- holding all 4
  GPUs while zero gangs are runnable. Re-checked after a delay: unchanged (stable).
  A permanent deadlock: neither gang can schedule its last pod (node full) and none
  release (pause pods do not terminate), all same priority so no preemption.
- **P2** atomic_fix: modelling each job as a single 3-GPU pod, one job Runs (3 GPUs)
  and the other is Pending (Unschedulable, insufficient GPU). One gang is complete;
  the queued job holds zero GPUs. Atomic admission (the Pod is scheduled all-or-
  nothing) is what breaks the deadlock.
- **P3** no_gang_primitive: of 62 API resource rows, zero name a gang/podgroup/
  coscheduling/queue object. Gang scheduling requires an out-of-tree scheduler
  (Volcano, the coscheduling plugin) -- absent by default.
- **P4** waste_contrast (headline): the multi-pod model holds 4 GPUs, strands all 4
  in incomplete gangs, and completes 0 gangs; the atomic model holds 3, strands 0,
  completes 1. Gang-blindness consumes more GPUs to do less work.

## Determinism / methodology

- The even 2/2 split is not left to chance: pods are created interleaved
  (a1, b1, a2, b2 each waited to Running) before the last pod of each gang, so the
  pool is exactly half-and-half by construction. Without interleaving the scheduler
  could give one gang 3 and the other 1; the study measures the deadlocking split
  deliberately and says so in PREREG and README.
- Stability is checked by comparing the Running-name set across a 6s re-check, not by
  a single snapshot -- the deadlock is shown to persist, not just to exist for an
  instant.
- All results are exact API-state counts, not timings.

## Honesty / disclosure

- The GPU is a fake integer extended resource (node-status patch, pause pods, no GPU
  compute). Disclosed in README and PREREG. The deadlock is a property of per-Pod
  scheduler admission, identical for `example.com/gpu` and `nvidia.com/gpu`. No GPU
  compute is measured or claimed.
- P2's queued job holds zero GPUs (it is not scheduled), so the atomic model's second
  job is cleanly waiting, not deadlocked -- stated explicitly rather than implying it
  runs.

## Verification

- `tools/verify.py` shares no code with `src/` or `analyze.py`; it re-reads
  `results/runs.jsonl` and re-derives every prediction from the recorded per-job
  counts with its own stranded/complete arithmetic and gang-token set. Exits non-zero
  on mismatch. VERIFY OK.
- Gate green: ruff, mypy --strict, pytest (7), pure-ASCII, no env leak, verify.

## Verdict

SHIP. All four pre-registered predictions held; the headline (P4, gang-blindness
strands more GPUs to complete fewer gangs) is a clean, deterministic contrast between
the multi-pod deadlock and the atomic escape on the same cluster.
