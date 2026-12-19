```research-node
{
  "id": "packed",
  "title": "Combine pruning and packing",
  "stage": "Integration",
  "status": "completed",
  "revision": "r2",
  "outcome": "mixed",
  "parents": [
    {
      "kind": "merges",
      "id": "index"
    },
    {
      "kind": "merges",
      "id": "codec"
    }
  ],
  "sources": [
    {
      "path": "results/replay.json",
      "sha256": "b59e588067283c8411296aaa7ec62f45f95ff33c5d1e3e3f4ea5f919e326cf8b"
    }
  ],
  "metrics": [
    {
      "name": "P95",
      "value": 85,
      "binding": {"file": "results/replay.json", "pointer": "/warm_ms/packed"},
      "unit": "ms",
      "protocol": "trace-A",
      "scope": "warm"
    }
  ],
  "held": [
    {
      "id": "launch",
      "text": "P95 stays below 150 ms even after restart."
    }
  ],
  "watch_metrics": [
    {
      "name": "Resident",
      "file": "results/replay.json",
      "pointer": "/packed_mib",
      "unit": "MiB",
      "protocol": "trace-A"
    }
  ]
}
```

## Observation

Warm p95 reached 85 ms with 48 MiB resident.

## Decision

Propose launch subject to restart testing.
