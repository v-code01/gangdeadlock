# gangdeadlock

**Kubernetes' scheduling atom is one Pod, so two competing multi-pod GPU jobs
deadlock -- each grabs a partial share and neither can run -- while one atomic
multi-GPU pod per job escapes it.**

A distributed-training job is a *gang*: it is useful only when all of its pods are
scheduled at once. Kubernetes has no built-in gang scheduling -- the default scheduler
admits one Pod at a time, greedily. This study drives a real single-node cluster
(minikube) and shows what that does to two competing gangs sharing a GPU pool: they
split the pool evenly, each stuck one pod short, holding every GPU while running
nothing. The punchline: gang-blindness makes the cluster consume *more* GPUs to
complete *fewer* jobs.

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
| P1 | Two 3-pod gangs (1 GPU/pod), interleaved | Each gang stuck at **2/3** Running, both last pods **Pending**, all **4** GPUs held, **0** gangs runnable, state **stable** -- permanent deadlock |
| P2 | Each job = one atomic **3-GPU** pod | One job **Running** (3 GPUs), the other cleanly **Pending** (Unschedulable, insufficient GPU) -- **1** gang runnable, no deadlock |
| P3 | Enumerate all 62 server API resource rows | **0** name a gang / podgroup / coscheduling / queue object -- the Pod is the only atomic scheduling unit |
| P4 | Waste contrast (from P1 vs P2) | Multi-pod holds **4** GPUs, strands **all 4**, completes **0** gangs; atomic holds **3**, strands **0**, completes **1** |

**The headline (P4):** gang-blindness strands GPUs. Under the multi-pod model the
cluster consumes *more* GPUs (4 vs 3) yet completes *fewer* gangs (0 vs 1): every one
of the 4 allocated GPUs is stranded in a gang that can never run, because the
scheduler filled the node with pods from two gangs and left each one pod short. The
atomic model consumes 3 GPUs for one running gang and leaves the second job cleanly
queued (holding zero GPUs) -- so nothing is stranded. The only in-tree fix is to make
the job a single Pod; anything multi-pod needs an out-of-tree gang scheduler.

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
