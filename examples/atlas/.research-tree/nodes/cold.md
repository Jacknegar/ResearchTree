```research-node
{
  "id": "cold",
  "title": "Restart without prefill",
  "stage": "Audit",
  "status": "completed",
  "revision": "r2",
  "outcome": "negative",
  "parents": [
    {
      "kind": "tests",
      "id": "packed"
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
      "value": 185,
      "binding": {"file": "results/replay.json", "pointer": "/cold_ms"},
      "unit": "ms",
      "protocol": "trace-A",
      "scope": "cold"
    }
  ]
}
```

## Observation

Cold p95 reached 185 ms against a 150 ms budget.

## Explanation

A restart clears cached blocks. Decoder setup time has not been isolated.

## Decision

Block unconditional launch.
