# Pre-registration: gangdeadlock

Committed to git BEFORE the benchmark is run. Not edited afterward.

## What is measured

On a real single-node Kubernetes cluster (minikube), GPUs are a fake integer
extended resource `example.com/gpu` advertised by patching the node status (G = 4).
Pods run a pause image (no GPU compute). A "job" is a gang of pods that is only useful
when ALL of its pods are scheduled at once (the all-or-nothing property of distributed
training). The study measures what the default kube-scheduler does with two competing
gangs on a shared GPU pool, and contrasts it with the only in-tree way to get
atomic scheduling: one multi-GPU pod per job.

Four scenarios, each an exact count of API state:

- **P1 multi_pod_deadlock.** Two jobs A and B, each a gang of 3 pods requesting 1 GPU
  (k = 3 pods, 3 GPUs/job; total demand 6 > G). Pods are created interleaved
  (A1, B1, A2, B2 each waited to Running, then A3, B3). Record running pods per job,
  Pending pods, and whether the state is stable across a re-check.
- **P2 atomic_fix.** Two jobs, each modelled as ONE pod requesting 3 GPUs (atomic).
  Record which job is Running and which is Pending.
- **P3 no_gang_primitive.** Enumerate every server API resource type; count those
  naming a gang / podgroup / coscheduling / queue primitive.
- **P4 waste_contrast.** From P1 and P2, compute GPUs stranded in non-runnable
  (incomplete) gangs and the number of fully-scheduled gangs, for each model.

## Predictions

**P1 - multi-pod gangs deadlock.** The two gangs split the pool evenly (each 2 of 3
pods Running), all G = 4 GPUs are held, ZERO gangs are fully scheduled, at least one
pod of each gang is Pending, and the state is stable (unchanged on re-check) - a
permanent deadlock. *Falsifier:* any gang reaches 3/3, fewer than 4 GPUs are
allocated, or the state resolves itself over time.

**P2 - atomic pods make progress.** With each job a single 3-GPU pod, exactly one job
is Running (holding 3 GPUs) and the other is Pending (Unschedulable, insufficient
GPU). One gang is fully scheduled; no deadlock. *Falsifier:* both Pending, or both
Running.

**P3 - no gang primitive.** The server exposes zero API resource types naming a
gang/podgroup/coscheduling/queue object by default - the Pod is the only atomic
scheduling unit. *Falsifier:* any such built-in or pre-installed type exists.

**P4 - gang-blindness strands GPUs (headline).** The multi-pod model holds MORE GPUs
than the atomic model (4 vs 3) while completing FEWER gangs (0 vs 1): all 4 consumed
GPUs are stranded in incomplete gangs, versus 0 stranded under the atomic model.
*Falsifier:* the multi-pod model strands no more GPUs than the atomic model, or
completes at least as many gangs.

## Commitment

P4 (gang-blindness consumes more GPUs to do less work: 4 GPUs stranded in 0 runnable
gangs, vs 3 GPUs for 1 runnable gang) is the headline; P1 establishes the deadlock,
P2 the atomic escape, P3 the structural cause (no built-in gang scheduling). The fake
GPU is an integer extended resource; the deadlock is a property of the scheduler's
per-Pod admission, identical for `example.com/gpu` and `nvidia.com/gpu`. Results are
reported as-is, including any falsified prediction.
