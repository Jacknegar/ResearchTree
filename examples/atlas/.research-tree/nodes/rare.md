```research-node
{
  "id": "rare",
  "title": "Replay rare keys",
  "stage": "Audit",
  "status": "completed",
  "revision": "r2",
  "outcome": "inconclusive",
  "parents": [
    {
      "kind": "tests",
      "id": "index"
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
      "value": 112,
      "unit": "ms",
      "protocol": "trace-B",
      "scope": "warm"
    }
  ]
}
```

## Observation

Trace B recall was 0.76. It lacks a matched baseline.

## Decision

Repeat with pruning disabled.
