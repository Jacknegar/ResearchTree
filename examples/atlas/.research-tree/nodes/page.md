```research-node
{
  "id": "page",
  "title": "Cache full pages",
  "stage": "Storage",
  "status": "completed",
  "revision": "r2",
  "outcome": "negative",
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
      "value": 153,
      "unit": "ms",
      "protocol": "trace-A",
      "scope": "warm"
    }
  ]
}
```

## Observation

Eviction coincided with p95 of 153 ms.

## Explanation

Eviction may increase allocation cost. A matched run with eviction disabled is missing.

## Decision

Drop full pages and test packed postings.
