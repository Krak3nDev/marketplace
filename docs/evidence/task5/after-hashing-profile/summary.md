# after-hashing-profile: 1 run(s)

- commit (`/version`): 150e1553363ceff07d2d6ce1b096bdd24018eca9
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 0
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.9 | 5.2 | 63.4 | 357.8 | 497.5 | 0.00 % | 0 |
| browse_catalog | 35.0 | 3.6 | 48.5 | 72.9 | 136.3 | 0.00 % | 0 |
| categories | 5.0 | 5.6 | 45.6 | 54.4 | 141.1 | 0.00 % | 0 |
| checkout_pay | 13.3 | 8.1 | 33.7 | 98.8 | 207.7 | 0.00 % | 0 |
| login | 2.0 | 242.3 | 453.7 | 478.4 | 497.5 | 0.00 % | 0 |
| my_orders | 8.0 | 15.0 | 62.5 | 118.3 | 194.9 | 0.00 % | 0 |
| product_page | 30.0 | 3.0 | 42.7 | 76.0 | 134.9 | 0.00 % | 0 |
| register | 0.5 | 380.9 | 473.8 | 485.3 | 487.6 | 0.00 % | 0 |
| seller_stats | 6.0 | 13.9 | 43.3 | 115.2 | 249.3 | 0.00 % | 0 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 60.8 |
| api_cpu_pct_of_1_core | 71.4 |
| api_throttled_s | 22.53 |
| api_cpu_s | 43.36 |
| api_rss_mb_start | 91.6 |
| api_rss_mb_max | 100.2 |
| api_rss_mb_end | 87.3 |
| db_cpu_pct_of_1_core | 13.5 |
| db_cpu_s | 8.22 |
| db_connections_max | 18 |
| db_exec_ms_per_request | 0.67 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 0 |
