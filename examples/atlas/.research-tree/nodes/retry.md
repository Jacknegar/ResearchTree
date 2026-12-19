```research-node
{
  "id": "retry",
  "title": "Test bounded prefill",
  "stage": "Follow-up",
  "status": "running",
  "revision": "r2",
  "outcome": "unassessed",
  "parents": [
    {
      "kind": "follows",
      "id": "limit"
    }
  ],
  "sources": [
    {
      "path": "results/replay.json",
      "sha256": "b59e588067283c8411296aaa7ec62f45f95ff33c5d1e3e3f4ea5f919e326cf8b"
    }
  ],
  "acceptance": {
    "state": "pending",
    "revision": "r2",
    "scope": "Decoder compatibility",
    "sources": [
      {
        "path": "reports/audit.md",
        "sha256": "22539e6708beb11efca34d09fb398237a5ae186227b42f35226ad7f878cf1c75"
      }
    ]
  }
}
```

## Observation

The replay queue is open.

## Decision

Measure memory peaks during prefill.
