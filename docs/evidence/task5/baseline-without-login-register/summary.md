# baseline-without-login-register: 3 run(s)

- commit (`/version`): c32e4575e44d479d7920e604aec355f814f5c29b
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 0, 0, 0
- API settings: -; scenarios: browse_catalog,categories,product_page,my_orders,seller_stats,checkout_pay, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 97.2 [97.2–97.6] | 3.3 [2.4–3.9] | 16.3 [14.6–21.3] | 30.9 [30.3–56.6] | 185.9 [84.4–339.2] | 0.00 % | 0 |
| browse_catalog | 35.0 [35.0–35.0] | 2.9 [2.1–3.2] | 8.7 [8.1–12.6] | 17.4 [15.1–24.1] | 46.7 [43.6–145.9] | 0.00 % | 0 |
| categories | 5.0 [5.0–5.0] | 4.1 [3.1–4.8] | 9.4 [8.2–11.0] | 40.4 [24.4–46.4] | 45.2 [43.1–95.1] | 0.00 % | 0 |
| checkout_pay | 13.2 [13.2–13.5] | 6.3 [5.3–7.5] | 22.0 [21.1–32.4] | 61.2 [35.9–100.1] | 185.9 [50.4–237.1] | 0.00 % | 0 |
| my_orders | 8.0 [8.0–8.0] | 10.3 [8.4–11.5] | 26.5 [22.9–43.5] | 57.0 [40.8–110.7] | 178.7 [84.4–339.2] | 0.00 % | 0 |
| product_page | 30.0 [30.0–30.0] | 2.2 [1.5–2.7] | 5.8 [4.4–8.3] | 10.5 [8.7–20.9] | 46.3 [44.7–147.8] | 0.00 % | 0 |
| seller_stats | 6.0 [6.0–6.0] | 12.1 [10.2–13.8] | 28.1 [25.1–36.5] | 45.7 [39.4–139.8] | 91.0 [53.2–228.7] | 0.00 % | 0 |

| resource (measured window) | run 1 | run 2 | run 3 |
|---|---|---|---|
| window_s | 59.7 | 60.0 | 59.7 |
| api_cpu_pct_of_1_core | 16.4 | 22.4 | 26.5 |
| api_throttled_s | 0.0 | 0.0 | 0.0 |
| api_cpu_s | 9.8 | 13.45 | 15.81 |
| api_rss_mb_start | 91.7 | 91.1 | 91.6 |
| api_rss_mb_max | 102.0 | 100.6 | 101.4 |
| api_rss_mb_end | 92.3 | 97.0 | 101.3 |
| db_cpu_pct_of_1_core | 11.3 | 13.1 | 14.4 |
| db_cpu_s | 6.72 | 7.85 | 8.63 |
| db_connections_max | 11 | 11 | 18 |
| db_exec_ms_per_request | 0.64 | 0.69 | 0.72 |
| db_refused_connections | 0 | 0 | 0 |
| k6 exit (99 = a target missed) | 0 | 0 | 0 |
