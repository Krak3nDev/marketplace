# after-x3: 1 run(s)

- commit (`/version`): 93c77e79c406f01eb60ff1c7808357ac14b02595
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9
- API settings: -; scenarios: all, rate scale 3.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 154.8 | 5004.1 | 5103.9 | 9999.2 | 10278.0 | 84.46 % | 7010 |
| browse_catalog | 42.2 | 5003.6 | 5040.6 | 5129.5 | 5254.0 | 76.62 % | 3769 |
| categories | 14.0 | 5003.8 | 5054.9 | 5143.2 | 5255.2 | 87.95 % | 63 |
| checkout_pay | 12.4 | 5004.7 | 5098.9 | 10001.4 | 10242.6 | 87.40 % | 59 |
| login | 5.6 | 5006.3 | 5234.6 | 5351.5 | 5470.5 | 88.62 % | 27 |
| my_orders | 22.1 | 5004.9 | 9997.3 | 10027.9 | 10278.0 | 95.56 % | 113 |
| product_page | 41.9 | 5003.6 | 5040.1 | 5112.1 | 5252.0 | 80.31 % | 2886 |
| register | 1.4 | 5008.0 | 5145.5 | 5232.7 | 5252.7 | 92.94 % | 6 |
| seller_stats | 15.1 | 5005.2 | 9986.7 | 10009.2 | 10209.5 | 93.61 % | 87 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 71.7 |
| api_cpu_pct_of_1_core | 33.2 |
| api_throttled_s | 8.57 |
| api_cpu_s | 23.82 |
| api_rss_mb_start | 91.8 |
| api_rss_mb_max | 157.9 |
| api_rss_mb_end | 145.5 |
| db_cpu_pct_of_1_core | 4.5 |
| db_cpu_s | 3.22 |
| db_connections_max | 21 |
| db_exec_ms_per_request | 0.1 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 99 |
