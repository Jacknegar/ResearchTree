```research-node
{
  "id": "base",
  "title": "Freeze trace A",
  "stage": "Protocol",
  "status": "completed",
  "revision": "r2",
  "outcome": "supported",
  "parents": [],
  "sources": [
    {
      "path": "results/replay.json",
      "sha256": "b59e588067283c8411296aaa7ec62f45f95ff33c5d1e3e3f4ea5f919e326cf8b"
    }
  ],
  "metrics": [
    {
      "name": "P95",
      "value": 120,
      "binding": {"file": "results/replay.json", "pointer": "/warm_ms/base"},
      "unit": "ms",
      "protocol": "trace-A",
      "scope": "warm"
    }
  ]
}
```

## Observation

Warm p95 is 120 ms over 1,000 queries.

## Decision

Freeze order and use the same clock.
