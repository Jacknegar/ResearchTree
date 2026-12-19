```research-node
{
  "id": "02-index",
  "title": "构建增量索引",
  "stage": "索引",
  "status": "completed",
  "outcome": "supported",
  "parents": [
    {
      "id": "01-base",
      "kind": "branches"
    }
  ],
  "sources": [
    "sample.json"
  ],
  "watch_metrics": [
    {
      "name": "P95",
      "file": "sample.json",
      "pointer": "/02-index/p95_ms",
      "unit": "ms",
      "protocol": "replay-v1 · 1000 queries · warm"
    },
    {
      "name": "Recall@10",
      "file": "sample.json",
      "pointer": "/02-index/recall_at_10",
      "unit": "",
      "protocol": "replay-v1 · 1000 queries · warm"
    }
  ]
}
```

## 观察结果

对相同查询，耗时降至 680 ms。

## 决定与下一步

保留增量索引方案，检查索引刷新期间的结果。
