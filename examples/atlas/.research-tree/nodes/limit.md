```research-node
{
  "id": "limit",
  "title": "Restrict the latency claim",
  "stage": "Audit",
  "status": "completed",
  "revision": "r2",
  "outcome": "mixed",
  "parents": [
    {
      "kind": "revises",
      "id": "packed"
    },
    {
      "kind": "tests",
      "id": "cold"
    }
  ],
  "sources": [
    {
      "path": "reports/audit.md",
      "sha256": "22539e6708beb11efca34d09fb398237a5ae186227b42f35226ad7f878cf1c75"
    }
  ],
  "held": [
    {
      "text": "Packed warm p95 is 35 ms below baseline.",
      "scope": "Trace A after prefill",
      "sources": [
        {
          "path": "results/replay.json",
          "sha256": "b59e588067283c8411296aaa7ec62f45f95ff33c5d1e3e3f4ea5f919e326cf8b"
        }
      ]
    }
  ],
  "retracted": [
    {
      "text": "Restart latency meets the budget.",
      "target": "packed#launch",
      "reason": "Cold p95 exceeds the limit by 35 ms.",
      "sources": [
        {
          "path": "reports/audit.md",
          "sha256": "22539e6708beb11efca34d09fb398237a5ae186227b42f35226ad7f878cf1c75"
        }
      ]
    }
  ],
  "acceptance": {
    "state": "stale",
    "revision": "r1",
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

The latency gain holds only after prefill.

## Decision

Keep the warm finding and withdraw restart coverage.
