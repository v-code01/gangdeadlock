# gangdeadlock frontier (regenerate with tools/analyze.py)
#
# Four probes on a G=4 fake-GPU node. Exact API-state counts.

multi_pod_deadlock running_per_job {'a': 2, 'b': 2} pending ['a3', 'b3'] stable True fully_scheduled_gangs 0 gpus_held 4
atomic_fix running_per_job {'a': 1} pending ['jb'] fully_scheduled_gangs 1 gpus_held 3
no_gang_primitive api_type_rows 62 gang_types 0 []
waste_contrast multi_stranded 4 multi_gangs 0 multi_held 4 atomic_stranded 0 atomic_gangs 1 atomic_held 3
