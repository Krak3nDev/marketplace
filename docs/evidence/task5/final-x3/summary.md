# final-x3: 1 run(s)

- commit (`/version`): b0a469e31edda65bb406e5301fc5f1a927752bf8
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 0
- API settings: -; scenarios: all, rate scale 3.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 156.8 | 5005.4 | 5247.8 | 10016.0 | 11372.3 | 83.46 % | 6919 |
| browse_catalog | 43.5 | 5004.9 | 5137.3 | 5271.7 | 5447.1 | 75.27 % | 3688 |
| categories | 13.9 | 5004.9 | 5143.2 | 5268.1 | 5434.8 | 85.42 % | 64 |
| checkout_pay | 13.0 | 5005.7 | 5214.5 | 9990.6 | 10064.7 | 82.97 % | 59 |
| login | 5.5 | 5007.8 | 10222.9 | 10804.8 | 11372.3 | 97.26 % | 31 |
| my_orders | 22.1 | 5006.3 | 10001.1 | 10093.4 | 10590.8 | 94.03 % | 116 |
| product_page | 42.3 | 5004.7 | 5133.0 | 5269.3 | 5446.1 | 80.14 % | 2863 |
| register | 1.4 | 5257.9 | 6037.4 | 6462.2 | 6797.8 | 89.02 % | 8 |
| seller_stats | 15.0 | 5006.1 | 9994.7 | 10080.9 | 10338.0 | 94.01 % | 90 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 71.9 |
| api_cpu_pct_of_1_core | 59.2 |
| api_throttled_s | 13.63 |
| api_cpu_s | 42.55 |
| api_rss_mb_start | 91.8 |
| api_rss_mb_max | 157.8 |
| api_rss_mb_end | 137.4 |
| db_cpu_pct_of_1_core | 5.3 |
| db_cpu_s | 3.82 |
| db_connections_max | 21 |
| db_idle_in_transaction_max | 20 |
| db_exec_ms_per_request | 0.1 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 99 |
