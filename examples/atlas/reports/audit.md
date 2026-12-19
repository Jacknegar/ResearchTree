# Synthetic replay log

All titles, authors, traces and values in this example are fictional.
On trace A (1,000 requests), warm p95 dropped from 120 to 85 ms with packed
postings. A full-page cache instead reached 153 ms. A restart cleared the
cache and p95 reached 185 ms, above the 150 ms budget. The original launch
recommendation conflated these conditions. Trace B tests rare keys only.
The decoder round trip passed on r2. This checks format compatibility only.
