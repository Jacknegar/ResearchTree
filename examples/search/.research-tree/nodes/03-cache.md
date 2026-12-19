```research-node
{
  "id": "03-cache",
  "title": "缓存热门查询",
  "stage": "缓存",
  "status": "completed",
  "outcome": "negative",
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
      "pointer": "/03-cache/p95_ms",
      "unit": "ms",
      "protocol": "replay-v1 · 1000 queries · warm"
    },
    {
      "name": "Recall@10",
      "file": "sample.json",
      "pointer": "/03-cache/recall_at_10",
      "unit": "",
      "protocol": "replay-v1 · 1000 queries · warm"
    }
  ]
}
```

## 观察结果

缓存淘汰期间第 95 百分位耗时升至 1150 ms。

## 原因与解释

淘汰与回退开销是候选解释，尚未隔离。

## 决定与下一步

暂停整页缓存，改测只缓存分词结果。
