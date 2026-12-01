# after-deadlock-fix-profile: 1 run(s)

- commit (`/version`): 3e24af5aef6c86b0b8d0ee2dd6c236d595ac6095
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 100.0 | 3.9 | 29.3 | 211.3 | 506.3 | 0.00 % | 0 |
| browse_catalog | 35.0 | 3.1 | 17.1 | 34.3 | 63.7 | 0.00 % | 0 |
| categories | 5.0 | 4.4 | 10.9 | 51.0 | 62.3 | 0.00 % | 0 |
| checkout_pay | 13.3 | 7.1 | 22.4 | 46.8 | 197.1 | 0.00 % | 0 |
| login | 2.0 | 209.9 | 482.1 | 487.3 | 506.3 | 0.00 % | 0 |
| my_orders | 8.0 | 13.0 | 31.1 | 72.5 | 222.0 | 0.00 % | 0 |
| product_page | 30.0 | 2.6 | 12.7 | 25.4 | 64.2 | 0.00 % | 0 |
| register | 0.5 | 204.0 | 241.7 | 252.3 | 256.9 | 0.00 % | 0 |
| seller_stats | 6.0 | 14.3 | 31.7 | 78.5 | 160.4 | 0.00 % | 0 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 60.2 |
| api_cpu_pct_of_1_core | 70.1 |
| api_throttled_s | 7.39 |
| api_cpu_s | 42.18 |
| api_rss_mb_start | 91.7 |
| api_rss_mb_max | 100.5 |
| api_rss_mb_end | 100.5 |
| db_cpu_pct_of_1_core | 12.5 |
| db_cpu_s | 7.5 |
| db_connections_max | 11 |
| db_idle_in_transaction_max | 5 |
| db_exec_ms_per_request | 0.53 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 0 |
