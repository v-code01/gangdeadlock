# gangdeadlock

**Kubernetes' scheduling atom is one Pod, so two competing multi-pod GPU jobs are
*exposed* to a deadlock the scheduler will neither prevent nor break -- while one
atomic multi-GPU pod per job is structurally immune.**

A distributed-training job is a *gang*: it is useful only when all of its pods are
scheduled at once. Kubernetes has no built-in gang scheduling -- the default scheduler
admits one Pod at a time, greedily. This study drives a real single-node cluster
(minikube) and shows the worst case that greedy per-Pod admission *permits*: two
competing gangs split the pool evenly, each stuck one pod short, holding every GPU
while running nothing, forever.

This deadlock is not inevitable on every run -- with two 3-pod gangs on 4 GPUs the
node holds 4 pods, so the split can be (3,1) (one gang runs) or (2,2) (both stuck).
The point is the asymmetry: **the multi-pod model has a catastrophic 0-gang case that
the scheduler offers no primitive to avoid or resolve, while the atomic model has
none** -- one atomic gang always runs regardless of arrival order. This study
constructs the (2,2) worst case deterministically (interleaved create-and-wait) to
measure it exactly; see the P1 row and Reproduce section.

## The GPU is a fake integer resource (disclosed)

GPUs here are not real. The node advertises an integer extended resource
`example.com/gpu = 4` by patching its status; pods run a `pause` image and do no GPU
compute. This is deliberate and honest: **the deadlock is a property of the
scheduler's per-Pod admission**, which is identical for `example.com/gpu` and
`nvidia.com/gpu`. No GPU compute is measured or claimed; the four findings are exact
API-state counts.

## Findings (G = 4 GPUs on the node)

| # | Scenario | Result |
|---|----------|--------|
| P1 | Two 3-pod gangs (1 GPU/pod), (2,2) worst case built via interleaving | Each gang stuck at **2/3** Running, both last pods **Pending**, all **4** GPUs held, **0** gangs runnable, state **stable** -- a permanent deadlock the scheduler permits |
| P2 | Each job = one atomic **3-GPU** pod | One job **Running** (3 GPUs), the other cleanly **Pending** (Unschedulable, insufficient GPU) -- **1** gang runnable, deadlock structurally impossible |
| P3 | Enumerate all 62 server API resource rows | **0** name a gang / podgroup / coscheduling / queue object -- the Pod is the only atomic scheduling unit |
| P4 | Worst-case contrast (from P1 vs P2) | Multi-pod's worst case holds **4** GPUs, strands **all 4**, completes **0** gangs; atomic's worst case holds **3**, strands **0**, completes **1** |

**The headline (P4):** guarantee vs. exposure. The atomic model's *worst* case is
still one gang running (its arrival order does not matter -- a 3-GPU pod schedules
whole or waits, so one always fits and runs). The multi-pod model's worst case is the
(2,2) deadlock measured here: all 4 GPUs stranded in gangs that can never run, 0 gangs
completing -- consuming *more* GPUs (4 vs 3) to do *less* work (0 vs 1 gang). Because
Kubernetes has no built-in gang primitive (P3), nothing in the default scheduler
prevents or resolves that case; the only in-tree escape is to make the job a single
atomic Pod. Anything genuinely multi-pod needs an out-of-tree gang scheduler
(Volcano, the coscheduling plugin).

## Reproduce

Requires a running minikube cluster and `kubectl` pointed at it.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tools/run_bench.py     # drives the cluster, writes results/runs.jsonl
./reproduce.sh                          # analyze + independent verify from the recorded run
```

`tools/run_bench.py` patches the node's GPU capacity and builds the deadlock by
creating the two gangs interleaved (create-and-wait), so the even 2/2 split is
deterministic, then records the four probes. `tools/verify.py` re-derives every
prediction from the recorded per-job counts with its own arithmetic (it shares no code
with `src/` or `analyze.py`) and exits non-zero on any mismatch.

## Layout

- `PREREG.md` -- predictions, committed before the run.
- `src/gangdeadlock.py` -- pure helpers (per-gang counting, stranded-GPU math,
  stability, gang-type matching).
- `tools/run_bench.py` -- drives the real cluster, records `results/runs.jsonl`.
- `tools/analyze.py` -- emits the frontier.
- `tools/verify.py` -- independent recompute of all four predictions.
- `tests/` -- unit tests for the pure helpers.
- `scripts/gate.sh` -- ruff, mypy `--strict`, pytest, ASCII, leak scan, verify.
- `REVIEW.md` -- pre-ship review notes.

## License

MIT.
