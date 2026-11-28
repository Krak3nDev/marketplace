# pool-x3-idle-in-transaction: 1 run(s)

- commit (`/version`): 47e4d4507c4d56c593cef0e9eeb04d823e65328b
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9
- API settings: -; scenarios: all, rate scale 3.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 155.6 | 5006.8 | 5286.8 | 10011.8 | 10779.4 | 85.92 % | 6957 |
| browse_catalog | 43.0 | 5006.0 | 5203.7 | 5359.4 | 5538.7 | 80.92 % | 3722 |
| categories | 13.9 | 5006.1 | 5197.9 | 5369.7 | 5522.8 | 87.56 % | 65 |
| checkout_pay | 12.5 | 5007.0 | 5251.0 | 9995.5 | 10064.5 | 87.83 % | 59 |
| login | 5.5 | 5009.7 | 5415.7 | 5702.3 | 6207.5 | 85.59 % | 27 |
| my_orders | 22.1 | 5007.9 | 10005.1 | 10119.9 | 10779.4 | 94.71 % | 117 |
| product_page | 42.2 | 5006.1 | 5199.9 | 5341.5 | 5539.7 | 81.86 % | 2871 |
| register | 1.4 | 5010.6 | 5279.9 | 5448.3 | 5467.5 | 87.95 % | 7 |
| seller_stats | 15.1 | 5008.6 | 9999.0 | 10192.3 | 10390.4 | 95.46 % | 89 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 72.4 |
| api_cpu_pct_of_1_core | 47.1 |
| api_throttled_s | 14.95 |
| api_cpu_s | 34.1 |
| api_rss_mb_start | 91.8 |
| api_rss_mb_max | 157.3 |
| api_rss_mb_end | 144.7 |
| db_cpu_pct_of_1_core | 5.6 |
| db_cpu_s | 4.05 |
| db_connections_max | 21 |
| db_idle_in_transaction_max | 20 |
| db_exec_ms_per_request | 0.09 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 99 |
