# after-hashing-x3: 1 run(s)

- commit (`/version`): 150e1553363ceff07d2d6ce1b096bdd24018eca9
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 0
- API settings: -; scenarios: all, rate scale 3.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 274.8 | 713.2 | 1888.6 | 9380.4 | 23286.0 | 51.92 % | 283 |
| browse_catalog | 103.5 | 648.1 | 1357.9 | 9118.0 | 22638.5 | 49.20 % | 88 |
| categories | 14.7 | 667.3 | 1550.7 | 9448.2 | 19699.3 | 52.71 % | 17 |
| checkout_pay | 20.0 | 730.8 | 2208.9 | 9053.3 | 17111.8 | 52.38 % | 26 |
| login | 5.9 | 1002.4 | 2796.5 | 8665.0 | 14047.3 | 52.56 % | 9 |
| my_orders | 23.4 | 997.9 | 2710.4 | 12697.6 | 23286.0 | 66.36 % | 37 |
| product_page | 88.8 | 647.9 | 1329.6 | 8872.0 | 22208.8 | 49.32 % | 72 |
| register | 1.5 | 895.7 | 3237.5 | 4797.8 | 7923.4 | 65.17 % | 2 |
| seller_stats | 16.9 | 1057.8 | 2367.2 | 11389.6 | 18503.8 | 59.65 % | 32 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 61.4 |
| api_cpu_pct_of_1_core | 99.5 |
| api_throttled_s | 87.05 |
| api_cpu_s | 61.12 |
| api_rss_mb_start | 91.1 |
| api_rss_mb_max | 141.7 |
| api_rss_mb_end | 132.9 |
| db_cpu_pct_of_1_core | 31.7 |
| db_cpu_s | 19.46 |
| db_connections_max | 95 |
| db_exec_ms_per_request | 0.35 |
| db_refused_connections | 8608 |
| k6 exit (99 = a target missed) | 99 |
