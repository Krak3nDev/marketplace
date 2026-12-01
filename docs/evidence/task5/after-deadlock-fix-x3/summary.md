# after-deadlock-fix-x3: 1 run(s)

- commit (`/version`): 84ac4f0da4c774b67acd074b11238d0e889f03c2
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9
- API settings: -; scenarios: all, rate scale 3.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 203.5 | 5050.4 | 9955.4 | 14883.6 | 21856.5 | 41.90 % | 4533 |
| browse_catalog | 65.9 | 4636.1 | 5189.2 | 5484.8 | 6035.1 | 32.86 % | 2348 |
| categories | 14.0 | 5040.6 | 5323.1 | 5686.4 | 6074.9 | 43.64 % | 59 |
| checkout_pay | 19.8 | 5052.9 | 9489.4 | 11078.9 | 15505.4 | 42.42 % | 94 |
| login | 5.1 | 5214.1 | 19564.3 | 20871.3 | 21856.5 | 61.56 % | 54 |
| my_orders | 21.4 | 5301.9 | 10482.6 | 15050.1 | 15630.3 | 70.72 % | 157 |
| product_page | 61.9 | 4759.7 | 5211.8 | 5501.4 | 6031.8 | 34.53 % | 1688 |
| register | 1.2 | 11025.4 | 16467.0 | 17343.5 | 18096.4 | 26.03 % | 18 |
| seller_stats | 14.2 | 5244.9 | 10422.0 | 14935.4 | 15327.5 | 64.32 % | 115 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 75.6 |
| api_cpu_pct_of_1_core | 99.8 |
| api_throttled_s | 54.39 |
| api_cpu_s | 75.45 |
| api_rss_mb_start | 91.7 |
| api_rss_mb_max | 161.8 |
| api_rss_mb_end | 140.5 |
| db_cpu_pct_of_1_core | 12.6 |
| db_cpu_s | 9.5 |
| db_connections_max | 21 |
| db_idle_in_transaction_max | 14 |
| db_exec_ms_per_request | 0.34 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 99 |
