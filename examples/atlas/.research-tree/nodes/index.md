```research-node
{
  "id": "index",
  "title": "Prune sparse postings",
  "stage": "Retrieval",
  "status": "completed",
  "revision": "r2",
  "outcome": "supported",
  "parents": [
    {
      "kind": "branches",
      "id": "base"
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
      "value": 0.1,
      "unit": "s",
      "protocol": "trace-A",
      "scope": "warm"
    }
  ]
}
```

## Observation

Warm p95 fell to 100 ms.

## Decision

Retain a separate rare-key slice.
