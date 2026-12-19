```research-node
{
  "id": "01-base",
  "title": "锁定搜索基线",
  "stage": "基线",
  "status": "completed",
  "outcome": "unassessed",
  "parents": [],
  "sources": [
    "sample.json"
  ],
  "watch_metrics": [
    {
      "name": "P95",
      "file": "sample.json",
      "pointer": "/01-base/p95_ms",
      "unit": "ms",
      "protocol": "replay-v1 · 1000 queries · warm"
    },
    {
      "name": "Recall@10",
      "file": "sample.json",
      "pointer": "/01-base/recall_at_10",
      "unit": "",
      "protocol": "replay-v1 · 1000 queries · warm"
    }
  ]
}
```

## 观察结果

同一批查询，记录第 95 百分位耗时与前十条召回率。

## 决定与下一步

将索引构建和查询缓存分开测试。
