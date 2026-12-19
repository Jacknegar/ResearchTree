```research-node
{
  "id": "codec",
  "title": "Round-trip the decoder",
  "stage": "Storage",
  "status": "completed",
  "revision": "r2",
  "outcome": "supported",
  "parents": [
    {
      "kind": "follows",
      "id": "page"
    }
  ],
  "sources": [
    {
      "path": "reports/audit.md",
      "sha256": "22539e6708beb11efca34d09fb398237a5ae186227b42f35226ad7f878cf1c75"
    }
  ],
  "acceptance": {
    "state": "accepted",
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

Decoded keys matched the input on r2.

## Decision

Accept the format for replay.
