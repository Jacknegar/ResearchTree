```research-node
{
  "id": "04-replay",
  "title": "重放更新请求",
  "stage": "索引",
  "status": "completed",
  "outcome": "supported",
  "parents": [
    {
      "id": "02-index",
      "kind": "tests"
    }
  ],
  "sources": [
    "sample.json"
  ],
  "watch_metrics": [
    {
      "name": "P95",
      "file": "sample.json",
      "pointer": "/04-replay/p95_ms",
      "unit": "ms",
      "protocol": "replay-v1 · 1000 queries · warm"
    },
    {
      "name": "Recall@10",
      "file": "sample.json",
      "pointer": "/04-replay/recall_at_10",
      "unit": "",
      "protocol": "replay-v1 · 1000 queries · warm"
    }
  ]
}
```

## 观察结果

重放查询时未观察到漏掉新文档的情况。

## 决定与下一步

允许与分词缓存合并。
