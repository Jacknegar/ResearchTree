```research-node
{
  "id": "05-tokens",
  "title": "只缓存分词结果",
  "stage": "缓存",
  "status": "completed",
  "outcome": "supported",
  "parents": [
    {
      "id": "03-cache",
      "kind": "revises"
    }
  ],
  "sources": [
    "sample.json"
  ],
  "watch_metrics": [
    {
      "name": "P95",
      "file": "sample.json",
      "pointer": "/05-tokens/p95_ms",
      "unit": "ms",
      "protocol": "replay-v1 · 1000 queries · warm"
    },
    {
      "name": "Recall@10",
      "file": "sample.json",
      "pointer": "/05-tokens/recall_at_10",
      "unit": "",
      "protocol": "replay-v1 · 1000 queries · warm"
    }
  ]
}
```

## 观察结果

相同回放下耗时为 820 ms，整页缓存的负结果保留。

## 决定与下一步

将缓存范围限制在分词阶段。
