```research-node
{
  "id": "06-merge",
  "title": "合并索引与分词缓存",
  "stage": "集成",
  "status": "completed",
  "outcome": "mixed",
  "parents": [
    {
      "id": "04-replay",
      "kind": "merges"
    },
    {
      "id": "05-tokens",
      "kind": "merges"
    }
  ],
  "sources": [
    "sample.json"
  ],
  "watch_metrics": [
    {
      "name": "P95",
      "file": "sample.json",
      "pointer": "/06-merge/p95_ms",
      "unit": "ms",
      "protocol": "replay-v1 · 1000 queries · warm"
    },
    {
      "name": "Recall@10",
      "file": "sample.json",
      "pointer": "/06-merge/recall_at_10",
      "unit": "",
      "protocol": "replay-v1 · 1000 queries · warm"
    }
  ]
}
```

## 观察结果

同一回放下，P95 从 1000 ms 降到 520 ms。首次启动尚未覆盖。

## 决定与下一步

保留两项改动，分别复查冷启动和低内存表现。
