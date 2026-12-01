"""Task 5 load harness: the image from Task 4 + PostgreSQL in Docker, k6 as the load, py-spy as the profiler.

    uv run python perf/run.py up                 # build the image at HEAD, start PostgreSQL, then `data`
    uv run python perf/run.py data               # fresh database: migrate, create-indexes, perf/dataset.sql, API
    uv run python perf/run.py load [--runs 3]    # restore the dataset, restart the API, k6 run; repeated
    uv run python perf/run.py profile            # one run with py-spy on the API process (CPU and idle stacks)
    uv run python perf/run.py explain            # EXPLAIN (ANALYZE, BUFFERS) of the hot queries, row counts, indexes
    uv run python perf/run.py down               # remove the t5-* containers and network

`make load-up`, `make load`, `make profile`, `make explain`, `make load-down` call these. Results go to
docs/evidence/task5/<label>/ (label: --label, default sha-<short HEAD>); every result records the commit that
`/version` reported. The image is built only from a clean tree (the SHA must name the code that ran), unless
ALLOW_DIRTY=1, which is recorded as dirty in every result.

Standard library only: it drives `docker` and `git` as subprocesses.
"""

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
PERF: Final = ROOT / "perf"
SCRATCH: Final = PERF / ".out"  # raw profiles and session ids: not committed (.gitignore)
EVIDENCE: Final = ROOT / "docs" / "evidence" / "task5"

NETWORK: Final = "t5-net"
DB: Final = "t5-db"
API: Final = "t5-api"
K6: Final = "t5-k6"
SPY: Final = "t5-pyspy"
IMAGE: Final = "marketplace:t5"
PG_IMAGE: Final = "postgres:16"
K6_IMAGE: Final = "grafana/k6:0.57.0"
SPY_IMAGE: Final = "t5-pyspy:0.4.1"
API_HOST_PORT: Final = 56580
DB_HOST_PORT: Final = 56532
# the API gets one CPU (a single uvicorn worker uses one core anyway; a small staging instance), the database two;
# fixed limits keep the runs comparable on a laptop that runs other containers too
API_CPUS: Final = "1"
API_MEMORY: Final = "512m"
DB_CPUS: Final = "2"
DB_MEMORY: Final = "1g"
K6_CPUS: Final = "2"
SECRET: Final = "load-test-only"  # a throwaway local value, not a real secret
DB_URL: Final = f"postgresql://load:load@{DB}:5432/marketplace"
PASSWORD: Final = "load-test-password"
BUYER_SESSIONS: Final = 60
SELLER_SESSIONS: Final = 20
WARMUP_SECONDS: Final = 10
DURATION_SECONDS: Final = 60
SPY_RATE: Final = 100


def sh(*command: str, stdin: bytes | None = None, check: bool = True, both: bool = False) -> str:
    done = subprocess.run(command, input=stdin, capture_output=True, check=False)
    if check and done.returncode != 0:
        sys.stderr.write(done.stdout.decode() + done.stderr.decode())
        raise SystemExit(f"failed ({done.returncode}): {' '.join(command)}")
    return done.stdout.decode(errors="replace") + (done.stderr.decode(errors="replace") if both else "")


def psql(sql: str, *, database: str = "marketplace") -> str:
    return sh(
        "docker",
        "exec",
        "-i",
        DB,
        "psql",
        "-q",
        "-X",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "load",
        "-d",
        database,
        stdin=sql.encode(),
    )


def head_sha() -> str:
    return sh("git", "-C", str(ROOT), "rev-parse", "HEAD").strip()


def dirty_files() -> list[str]:
    """Uncommitted changes outside the results folder (results are written between runs)."""
    lines = sh("git", "-C", str(ROOT), "status", "--porcelain").splitlines()
    return [line for line in lines if "docs/evidence/task5/" not in line and "perf/.out" not in line]


# ---------- up / down ----------


def up() -> None:
    dirty = dirty_files()
    if dirty and os.environ.get("ALLOW_DIRTY") != "1":
        raise SystemExit("uncommitted changes, the image would not match /version:\n" + "\n".join(dirty))
    sha = head_sha()
    print(f"image {IMAGE} at {sha}{' (dirty)' if dirty else ''}")
    sh(
        "docker",
        "build",
        "-q",
        "--build-arg",
        f"GIT_SHA={sha}",
        "--label",
        f"t5.dirty={bool(dirty)}",
        "-t",
        IMAGE,
        str(ROOT),
    )
    sh("docker", "build", "-q", "-f", str(PERF / "pyspy.Dockerfile"), "-t", SPY_IMAGE, str(PERF))
    down()
    sh("docker", "network", "create", NETWORK)
    sh(
        "docker",
        "run",
        "-d",
        "--name",
        DB,
        "--network",
        NETWORK,
        "--cpus",
        DB_CPUS,
        "--memory",
        DB_MEMORY,
        "-e",
        "POSTGRES_USER=load",
        "-e",
        "POSTGRES_PASSWORD=load",
        "-e",
        "POSTGRES_DB=marketplace",
        "-p",
        f"127.0.0.1:{DB_HOST_PORT}:5432",
        PG_IMAGE,
        "-c",
        "shared_preload_libraries=pg_stat_statements",
        "-c",
        "pg_stat_statements.track=top",
        "-c",
        "track_io_timing=on",
    )
    while sh("docker", "exec", DB, "pg_isready", "-U", "load", "-d", "marketplace", check=False).find("accepting") < 0:
        time.sleep(1)
    time.sleep(2)  # the image's entrypoint restarts the server once after initdb
    while sh("docker", "exec", DB, "pg_isready", "-U", "load", "-d", "marketplace", check=False).find("accepting") < 0:
        time.sleep(1)
    data()


def data() -> None:
    """A fresh database: Task 4's deploy steps, then the dataset; kept as the template every run starts from."""
    sh("docker", "rm", "-f", API, check=False)
    for statement in (
        "DROP DATABASE IF EXISTS marketplace WITH (FORCE);",
        "DROP DATABASE IF EXISTS dataset;",
        "CREATE DATABASE marketplace;",
    ):
        psql(statement, database="postgres")
    psql("CREATE EXTENSION IF NOT EXISTS pg_stat_statements;")
    # the deploy steps of Task 4, in their order: structural migrations, then the online indexes
    for step in ("migrate", "create-indexes"):
        sh(
            "docker",
            "run",
            "--rm",
            "--network",
            NETWORK,
            "-e",
            f"DATABASE_URL={DB_URL}",
            "-e",
            f"PAYMENT_WEBHOOK_SECRET={SECRET}",
            IMAGE,
            "marketplace",
            step,
        )
    counts = psql((PERF / "dataset.sql").read_text())
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "dataset.txt").write_text(counts)
    print(counts)
    # checkout and register change the data: every run restores this copy
    psql("CREATE DATABASE dataset TEMPLATE marketplace;", database="postgres")
    start_api()
    print(f"ready: http://127.0.0.1:{API_HOST_PORT}/api  version {api_version()}")


def down() -> None:
    for container in (K6, SPY, API, DB):
        sh("docker", "rm", "-f", container, check=False)
    sh("docker", "network", "rm", NETWORK, check=False)


def api_env() -> list[str]:
    """Extra settings for the API container, e.g. API_ENV="PASSWORD_HASHING_THREADS=1" (recorded in every result)."""
    return os.environ.get("API_ENV", "").split()


def start_api() -> None:
    sh(
        "docker",
        "run",
        "-d",
        "--name",
        API,
        "--network",
        NETWORK,
        "--cpus",
        API_CPUS,
        "--memory",
        API_MEMORY,
        "-e",
        f"DATABASE_URL={DB_URL}",
        "-e",
        f"PAYMENT_WEBHOOK_SECRET={SECRET}",
        "-p",
        f"127.0.0.1:{API_HOST_PORT}:8000",
        *(f"-e={setting}" for setting in api_env()),
        IMAGE,
    )
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{API_HOST_PORT}/api/ready", timeout=2) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(0.5)
    raise SystemExit("the API did not become ready:\n" + sh("docker", "logs", "--tail", "40", API, check=False))


def api_version() -> str:
    with urllib.request.urlopen(f"http://127.0.0.1:{API_HOST_PORT}/api/version", timeout=5) as response:
        commit: str = json.load(response)["commit"]
    return commit


def restore() -> None:
    """The same data before every run: drop the database, copy it from the template, restart the API."""
    sh("docker", "rm", "-f", API, check=False)
    psql("DROP DATABASE IF EXISTS marketplace WITH (FORCE);", database="postgres")
    psql("CREATE DATABASE marketplace TEMPLATE dataset;", database="postgres")
    psql("SELECT pg_stat_statements_reset(); SELECT pg_stat_reset();")
    start_api()


def log_in_sessions() -> Path:
    def session_of(email: str) -> str:
        request = urllib.request.Request(
            f"http://127.0.0.1:{API_HOST_PORT}/api/auth/login",
            data=json.dumps({"email": email, "password": PASSWORD}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            cookie = SimpleCookie(response.headers["set-cookie"])
        return cookie["session_id"].value

    sessions = {
        "buyers": [session_of(f"buyer{n * 37}@load.test") for n in range(1, BUYER_SESSIONS + 1)],
        "sellers": [session_of(f"seller{n}@load.test") for n in range(1, SELLER_SESSIONS + 1)],
    }
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = SCRATCH / "sessions.json"
    path.write_text(json.dumps(sessions))
    return path


# ---------- resource sampling ----------


@dataclass
class Sample:
    t: float
    api_cpu_usec: int
    api_throttled_usec: int
    api_rss_kb: int
    api_threads: int
    db_cpu_usec: int
    db_memory_bytes: int
    db_connections: int
    db_idle_in_transaction: int


def _cgroup(container: str, extra: str = "") -> dict[str, int]:
    out = sh(
        "docker",
        "exec",
        container,
        "sh",
        "-c",
        f"cat /sys/fs/cgroup/cpu.stat; echo memory_current $(cat /sys/fs/cgroup/memory.current){extra}",
        check=False,
    )
    values: dict[str, int] = {}
    for line in out.splitlines():
        parts = line.replace(":", " ").split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0]] = int(parts[1])
    return values


class Sampler(threading.Thread):
    """Every second: the API container's CPU time, throttling and the server's RSS; the database's CPU time."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.samples: list[Sample] = []
        self._stop_event = threading.Event()
        self._t0 = time.monotonic()

    def run(self) -> None:
        while not self._stop_event.is_set():
            api = _cgroup(API, "; grep -E 'VmRSS|Threads' /proc/1/status")
            db = _cgroup(DB)
            # all connections of the app's database, and those holding a transaction open while doing nothing (a
            # request that took a connection and now waits for something else, e.g. a password hash)
            connections, _, idle = _scalar(
                "SELECT count(*) || ' ' || count(*) FILTER (WHERE state = 'idle in transaction')"
                " FROM pg_stat_activity WHERE datname = 'marketplace'",
                check=False,
            ).partition(" ")
            if api and db:
                self.samples.append(
                    Sample(
                        t=round(time.monotonic() - self._t0, 2),
                        api_cpu_usec=api.get("usage_usec", 0),
                        api_throttled_usec=api.get("throttled_usec", 0),
                        api_rss_kb=api.get("VmRSS", 0),
                        api_threads=api.get("Threads", 0),
                        db_cpu_usec=db.get("usage_usec", 0),
                        db_memory_bytes=db.get("memory_current", 0),
                        db_connections=int(connections) if connections.isdigit() else -1,
                        db_idle_in_transaction=int(idle) if idle.isdigit() else -1,
                    )
                )
            self._stop_event.wait(1.0)

    def stop(self) -> list[Sample]:
        self._stop_event.set()
        self.join()
        return self.samples


def write_samples(samples: list[Sample], path: Path) -> None:
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "t_s",
                "api_cpu_pct",
                "api_throttled_ms",
                "api_rss_mb",
                "api_threads",
                "db_cpu_pct",
                "db_memory_mb",
                "db_connections",
                "db_idle_in_transaction",
            ]
        )
        for before, after in zip(samples, samples[1:]):
            wall = (after.t - before.t) * 1_000_000
            writer.writerow(
                [
                    after.t,
                    round(100 * (after.api_cpu_usec - before.api_cpu_usec) / wall, 1),
                    round((after.api_throttled_usec - before.api_throttled_usec) / 1000, 1),
                    round(after.api_rss_kb / 1024, 1),
                    after.api_threads,
                    round(100 * (after.db_cpu_usec - before.db_cpu_usec) / wall, 1),
                    round(after.db_memory_bytes / 1024 / 1024, 1),
                    after.db_connections,
                    after.db_idle_in_transaction,
                ]
            )


def resources(samples: list[Sample], *, measured_from: float) -> dict[str, float]:
    window = [sample for sample in samples if sample.t >= measured_from]
    if len(window) < 2:
        return {}
    first, last = window[0], window[-1]
    wall_usec = (last.t - first.t) * 1_000_000
    return {
        "window_s": round(last.t - first.t, 1),
        "api_cpu_pct_of_1_core": round(100 * (last.api_cpu_usec - first.api_cpu_usec) / wall_usec, 1),
        "api_throttled_s": round((last.api_throttled_usec - first.api_throttled_usec) / 1_000_000, 2),
        "api_cpu_s": round((last.api_cpu_usec - first.api_cpu_usec) / 1_000_000, 2),
        "api_rss_mb_start": round(samples[0].api_rss_kb / 1024, 1),
        "api_rss_mb_max": round(max(sample.api_rss_kb for sample in samples) / 1024, 1),
        "api_rss_mb_end": round(samples[-1].api_rss_kb / 1024, 1),
        "db_cpu_pct_of_1_core": round(100 * (last.db_cpu_usec - first.db_cpu_usec) / wall_usec, 1),
        "db_cpu_s": round((last.db_cpu_usec - first.db_cpu_usec) / 1_000_000, 2),
        "db_connections_max": max(sample.db_connections for sample in samples),
        "db_idle_in_transaction_max": max(sample.db_idle_in_transaction for sample in samples),
    }


# ---------- one run ----------


@dataclass
class RunResult:
    label: str
    run: int
    commit: str
    image_dirty: bool
    started_at: str
    rate_scale: float
    scenarios: str
    api_env: str
    k6_exit: int
    host: dict[str, str]
    overall: dict[str, float]
    per_scenario: dict[str, dict[str, float]] = field(default_factory=dict)
    resources: dict[str, float] = field(default_factory=dict)
    db_exec_ms_per_request: float = 0.0
    db_refused_connections: int = 0


def image_dirty() -> bool:
    return (
        sh("docker", "image", "inspect", IMAGE, "--format", '{{ index .Config.Labels "t5.dirty" }}').strip() == "True"
    )


def stats_of(metrics: dict[str, dict[str, dict[str, float]]], tag: str) -> dict[str, float]:
    duration = metrics.get(f"http_req_duration{{{tag}}}", {}).get("values", {})
    failed = metrics.get(f"http_req_failed{{{tag}}}", {}).get("values", {})
    requests = metrics.get(f"http_reqs{{{tag}}}", {}).get("values", {})
    dropped = metrics.get(f"dropped_iterations{{{tag}}}", {}).get("values", {})
    count = requests.get("count", 0.0)
    return {
        "requests": count,
        "rps": round(count / DURATION_SECONDS, 2),
        "p50_ms": round(duration.get("med", 0.0), 1),
        "p95_ms": round(duration.get("p(95)", 0.0), 1),
        "p99_ms": round(duration.get("p(99)", 0.0), 1),
        "max_ms": round(duration.get("max", 0.0), 1),
        "avg_ms": round(duration.get("avg", 0.0), 1),
        "error_rate": round(failed.get("rate", 0.0), 4),
        "dropped_iterations": dropped.get("count", 0.0),
    }


def one_run(*, label: str, run: int, scenarios: str, rate_scale: float, profile: bool) -> RunResult:
    started_at = datetime.now(UTC).isoformat(timespec="seconds")
    out = EVIDENCE / label / f"run-{run}"
    out.mkdir(parents=True, exist_ok=True)
    restore()
    commit = api_version()
    sessions = log_in_sessions()
    psql("SELECT pg_stat_statements_reset(); SELECT pg_stat_reset();")  # the logins above are not the load
    env = [
        f"-e=RUN_ID={label}-{run}",
        f"-e=RATE_SCALE={rate_scale}",
        f"-e=PAYMENT_WEBHOOK_SECRET={SECRET}",
        f"-e=DURATION={DURATION_SECONDS}s",
        f"-e=WARMUP={WARMUP_SECONDS}s",
    ]
    if scenarios:
        env.append(f"-e=SCENARIOS={scenarios}")
    since = datetime.now(UTC).isoformat(timespec="seconds")
    sampler = Sampler()
    sampler.start()
    spies: list[str] = []
    if profile:
        raw_dir = SCRATCH / label
        raw_dir.mkdir(parents=True, exist_ok=True)
        # one recorder, --nonblocking: it reads the process's memory without pausing it (a stop-the-world sampler
        # stretches the latencies it measures). --idle --threads: every thread's stack, also the event loop waiting
        # in select(), so CPU vs waiting can be counted; the CPU flame graph is drawn from the same samples
        sh("docker", "rm", "-f", SPY, check=False)
        sh(
            "docker",
            "run",
            "-d",
            "--name",
            SPY,
            f"--pid=container:{API}",
            "--cap-add",
            "SYS_PTRACE",
            "-v",
            f"{raw_dir}:/out",
            SPY_IMAGE,
            "record",
            "--pid",
            "1",
            "--rate",
            str(SPY_RATE),
            "--nonblocking",
            "--idle",
            "--threads",
            "--format",
            "raw",
            "--output",
            "/out/pyspy-idle.txt",
            "--duration",
            str(WARMUP_SECONDS + DURATION_SECONDS),
        )
        spies.append(SPY)
    k6 = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--name",
            K6,
            "--network",
            NETWORK,
            "--cpus",
            K6_CPUS,
            "-v",
            f"{PERF}:/scripts:ro",
            "-v",
            f"{sessions.parent}:/data:ro",
            "-v",
            f"{out}:/out",
            *env,
            K6_IMAGE,
            "run",
            "--quiet",
            "/scripts/load.js",
        ],
        capture_output=True,
        check=False,
    )
    samples = sampler.stop()
    for container in spies:
        sh("docker", "wait", container, check=False)
        (SCRATCH / label / f"{container}.log").write_text(sh("docker", "logs", container, check=False))
        sh("docker", "rm", "-f", container, check=False)
    (out / "k6-output.txt").write_text(k6.stdout.decode() + k6.stderr.decode())
    write_samples(samples, out / "resources.csv")
    summary = json.loads((out / "k6-summary.json").read_text())
    metrics: dict[str, dict[str, dict[str, float]]] = summary["metrics"]
    names = [key.split("scenario:")[1].rstrip("}") for key in metrics if key.startswith("http_reqs{scenario:")]
    statements = psql(
        "COPY (SELECT calls, round(total_exec_time::numeric, 1) AS total_ms, round(mean_exec_time::numeric, 3)"
        " AS mean_ms, rows, shared_blks_hit, shared_blks_read, left(regexp_replace(query, '\\s+', ' ', 'g'), 400)"
        " AS query FROM pg_stat_statements WHERE dbid = (SELECT oid FROM pg_database WHERE datname = 'marketplace')"
        " ORDER BY total_exec_time DESC LIMIT 25) TO STDOUT WITH CSV HEADER;"
    )
    (out / "pg-statements.csv").write_text(statements)
    tables = psql(
        "COPY (SELECT relname, n_live_tup, seq_scan, seq_tup_read, idx_scan, idx_tup_fetch, n_tup_ins, n_tup_upd"
        " FROM pg_stat_user_tables ORDER BY seq_tup_read DESC) TO STDOUT WITH CSV HEADER;"
    )
    (out / "pg-tables.csv").write_text(tables)
    db_total_ms = float(
        _scalar(
            "SELECT coalesce(sum(total_exec_time), 0) FROM pg_stat_statements"
            " WHERE dbid = (SELECT oid FROM pg_database WHERE datname = 'marketplace')"
        )
    )
    overall = stats_of(metrics, "load:yes")
    result = RunResult(
        label=label,
        run=run,
        commit=commit,
        image_dirty=image_dirty(),
        started_at=started_at,  # results before this fix recorded the end of the run here
        rate_scale=rate_scale,
        scenarios=scenarios or "all",
        api_env=" ".join(api_env()) or "-",
        k6_exit=k6.returncode,
        host=host_info(),
        overall=overall,
        per_scenario={name: stats_of(metrics, f"scenario:{name}") for name in sorted(names)},
        resources=resources(samples, measured_from=WARMUP_SECONDS),
        # includes the warm-up's statements: an upper bound per measured request
        db_exec_ms_per_request=round(db_total_ms / overall["requests"], 2) if overall["requests"] else 0.0,
        # PostgreSQL's own log: connections it refused (max_connections reached) during this run
        db_refused_connections=sh("docker", "logs", "--since", since, DB, check=False, both=True).count(
            "too many clients"
        ),
    )
    (out / "result.json").write_text(json.dumps(asdict(result), indent=1))
    print(f"{label} run {run}: commit {commit[:12]} overall {overall} resources {result.resources}")
    return result


def _scalar(sql: str, *, check: bool = True) -> str:
    return sh(
        "docker", "exec", "-i", DB, "psql", "-q", "-X", "-At", "-U", "load", "-d", "marketplace", "-c", sql, check=check
    ).strip()


def host_info() -> dict[str, str]:
    docker = sh("docker", "info", "--format", "{{.NCPU}} CPUs, {{.MemTotal}} bytes, server {{.ServerVersion}}").strip()
    model = sh("sysctl", "-n", "machdep.cpu.brand_string", check=False).strip() or platform.processor()
    return {
        "machine": f"{model}, {os.cpu_count()} logical CPUs, {platform.system()} {platform.release()}",
        "docker_vm": docker,
        "limits": f"api {API_CPUS} CPU / {API_MEMORY}, db {DB_CPUS} CPU / {DB_MEMORY}, k6 {K6_CPUS} CPU",
        "other_containers": str(
            sum(1 for name in sh("docker", "ps", "--format", "{{.Names}}").split() if not name.startswith("t5-"))
        ),
    }


# ---------- report ----------


def report(label: str) -> None:
    results = [json.loads(path.read_text()) for path in sorted((EVIDENCE / label).glob("run-*/result.json"))]
    if not results:
        raise SystemExit(f"no runs in {EVIDENCE / label}")
    commits = sorted({result["commit"] for result in results})
    lines = [
        f"# {label}: {len(results)} run(s)",
        "",
        f"- commit (`/version`): {', '.join(commits)}"
        + (" — image built from a dirty tree" if any(result["image_dirty"] for result in results) else ""),
        f"- host: {results[0]['host']['machine']}; Docker VM: {results[0]['host']['docker_vm']}",
        f"- limits: {results[0]['host']['limits']}; other containers running: "
        + ", ".join(result["host"]["other_containers"] for result in results),
        f"- API settings: {results[0].get('api_env', '-')}; scenarios: {results[0]['scenarios']}, "
        f"rate scale {results[0]['rate_scale']}, "
        f"{WARMUP_SECONDS} s warm-up + {DURATION_SECONDS} s measured per run",
        "",
        "Median of the runs, [min–max] across runs.",
        "",
        "| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |",
        "|---|---|---|---|---|---|---|---|",
    ]
    rows: list[tuple[str, list[dict[str, float]]]] = [("**all (load:yes)**", [r["overall"] for r in results])]
    for name in results[0]["per_scenario"]:
        rows.append((name, [r["per_scenario"][name] for r in results if name in r["per_scenario"]]))

    def cell(values: list[dict[str, float]], key: str, digits: int = 1) -> str:
        numbers = [value[key] for value in values]
        middle = statistics.median(numbers)
        if len(numbers) == 1:
            return f"{middle:.{digits}f}"
        return f"{middle:.{digits}f} [{min(numbers):.{digits}f}–{max(numbers):.{digits}f}]"

    for index, (name, values) in enumerate(rows):
        errors = f"{100 * statistics.median(v['error_rate'] for v in values):.2f} %"
        if index == 0:  # k6 tags dropped iterations per scenario only: the overall row is their sum
            total = sum(s["dropped_iterations"] for r in results for s in r["per_scenario"].values())
        else:
            total = sum(v["dropped_iterations"] for v in values)
        dropped = f"{total:.0f}"
        lines.append(
            f"| {name} | {cell(values, 'rps')} | {cell(values, 'p50_ms')} | {cell(values, 'p95_ms')} | "
            f"{cell(values, 'p99_ms')} | {cell(values, 'max_ms')} | {errors} | {dropped} |"
        )
    lines += [
        "",
        "| resource (measured window) | " + " | ".join(f"run {r['run']}" for r in results) + " |",
        "|---|" + "---|" * len(results),
    ]
    keys = list(results[0]["resources"])
    for key in keys:
        lines.append(f"| {key} | " + " | ".join(str(r["resources"].get(key, "")) for r in results) + " |")
    lines.append("| db_exec_ms_per_request | " + " | ".join(str(r["db_exec_ms_per_request"]) for r in results) + " |")
    lines.append(
        "| db_refused_connections | " + " | ".join(str(r.get("db_refused_connections", "")) for r in results) + " |"
    )
    lines.append("| k6 exit (99 = a target missed) | " + " | ".join(str(r["k6_exit"]) for r in results) + " |")
    (EVIDENCE / label / "summary.md").write_text("\n".join(lines) + "\n")
    with (EVIDENCE / label / "runs.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "label",
                "run",
                "commit",
                "scenario",
                "rps",
                "p50_ms",
                "p95_ms",
                "p99_ms",
                "max_ms",
                "error_rate",
                "dropped_iterations",
            ]
        )
        for result in results:
            for name, value in [("all", result["overall"]), *result["per_scenario"].items()]:
                writer.writerow(
                    [
                        label,
                        result["run"],
                        result["commit"],
                        name,
                        value["rps"],
                        value["p50_ms"],
                        value["p95_ms"],
                        value["p99_ms"],
                        value["max_ms"],
                        value["error_rate"],
                        value["dropped_iterations"],
                    ]
                )
    print("\n".join(lines))


# ---------- profile analysis ----------


def analyse_profile(label: str) -> None:
    """CPU vs waiting from the idle-inclusive stacks of the event loop thread, and the top functions and modules."""
    raw = (SCRATCH / label / "pyspy-idle.txt").read_text(errors="replace").splitlines()
    loop_total = 0
    waiting = 0
    by_frame: Counter[str] = Counter()
    by_leaf: Counter[str] = Counter()
    by_area: Counter[str] = Counter()
    other_threads: Counter[str] = Counter()
    busy_stacks: Counter[tuple[str, ...]] = Counter()
    for line in raw:
        stack, _, count_text = line.rpartition(" ")
        if not count_text.isdigit():
            continue
        count = int(count_text)
        frames = stack.split(";")
        thread = frames[0].partition(": ")[2]  # --threads: "thread (1): MainThread"
        if thread != "MainThread":
            leaf = frames[-1]
            if "_worker (concurrent/futures/thread.py" not in leaf and "wait (threading.py" not in leaf:
                other_threads[leaf] += count
            continue
        loop_total += count
        leaf = frames[-1]
        if leaf.startswith("select (selectors.py"):
            waiting += count
            continue
        by_leaf[leaf] += count
        busy_stacks[tuple(frames[1:])] += count
        for frame in dict.fromkeys(frames[1:]):
            by_frame[frame] += count
        by_area[_area(frames)] += count
    busy = loop_total - waiting
    (EVIDENCE / label / "flamegraph.svg").write_text(flame_graph(busy_stacks, title=f"{label}: event loop on CPU"))
    out = EVIDENCE / label / "profile.md"
    lines = [
        f"# py-spy profile: {label}",
        "",
        f"Event loop thread (MainThread), {loop_total} samples at 100 Hz: waiting in select() (idle: waiting for the"
        f" network or the database) {waiting} = {100 * waiting / loop_total:.1f} %, running Python/C code"
        f" {busy} = {100 * busy / loop_total:.1f} %.",
        "",
        "## Where the busy samples go (by area, the first matching frame from the leaf)",
        "",
        "| area | samples | % of busy |",
        "|---|---|---|",
        *[f"| {area} | {count} | {100 * count / busy:.1f} |" for area, count in by_area.most_common()],
        "",
        "## Top 25 functions, inclusive (% of busy samples with the function on the stack)",
        "",
        "| function | % |",
        "|---|---|",
        *[
            f"| `{frame}` | {100 * count / busy:.1f} |"
            for frame, count in by_frame.most_common(60)
            if not frame.startswith(
                (
                    "<module>",
                    "main (",
                    "run (",
                    "serve (",
                    "run_forever",
                    "run_until_complete",
                    "_run_once",
                    "_run (asyncio/events.py",
                    "_bootstrap",
                )
            )
        ][:25],
        "",
        "## Top 15 leaf functions (self time, % of busy samples)",
        "",
        "| function | % |",
        "|---|---|",
        *[f"| `{frame}` | {100 * count / busy:.1f} |" for frame, count in by_leaf.most_common(15)],
        "",
        "Other threads (busy leaves, samples): "
        + (", ".join(f"`{leaf}` {count}" for leaf, count in other_threads.most_common(5)) or "none"),
    ]
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


@dataclass
class _Node:
    count: int = 0
    children: dict[str, "_Node"] = field(default_factory=dict)


def flame_graph(stacks: Counter[tuple[str, ...]], *, title: str, width: int = 1600, row: int = 16) -> str:
    """A plain SVG flame graph (root at the bottom); a frame's width is its share of the samples, hover for text."""
    root = _Node()
    for stack, count in stacks.items():
        node = root
        node.count += count
        for frame in stack:
            node = node.children.setdefault(frame, _Node())
            node.count += count
    rects: list[str] = []
    depth_max = 0

    def draw(node: _Node, name: str, x: float, depth: int) -> None:
        nonlocal depth_max
        share = node.count / root.count
        w = share * width
        if w < 0.5:
            return
        depth_max = max(depth_max, depth)
        hue = 20 + zlib.crc32(name.split(" (")[-1].split("/")[0].encode()) % 40
        label = name if len(name) * 6.5 < w else (name[: max(int(w / 6.5) - 2, 0)] + "..") if w > 30 else ""
        text = name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        shown = label.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        rects.append(
            f"<g><title>{text} — {node.count} samples, {100 * share:.1f} %</title>"
            f'<rect x="{x:.1f}" y="{{y{depth}}}" width="{w:.1f}" height="{row - 1}" fill="hsl({hue},80%,60%)"/>'
            f'<text x="{x + 3:.1f}" y="{{t{depth}}}">{shown}</text></g>'
        )
        offset = x
        for child_name, child in sorted(node.children.items()):
            draw(child, child_name, offset, depth + 1)
            offset += child.count / root.count * width

    draw(root, f"all busy samples ({root.count})", 0.0, 0)
    height = (depth_max + 2) * row + 30
    body = "\n".join(rects)
    for depth in range(depth_max + 1):
        y = height - (depth + 1) * row
        body = body.replace(f'"{{y{depth}}}"', f'"{y}"').replace(f'"{{t{depth}}}"', f'"{y + row - 4}"')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="monospace"'
        f' font-size="11"><rect width="100%" height="100%" fill="#fff"/>'
        f'<text x="4" y="16" font-size="14">{title}</text>\n{body}\n</svg>\n'
    )


AREAS: Final = (
    ("password hashing (bcrypt)", ("hasher.py", "bcrypt")),
    (
        "logging (SQL and app lines)",
        (
            "logging/__init__.py",
            "colorlog",
            "marketplace/main/log.py",
            "asgi_correlation_id/log_filters.py",
            "setup.py:1",
        ),
    ),
    ("JSON (response / json_shape decode)", ("orjson", "json/", "jsonable_encoder", "serialize_response")),
    ("SQLAlchemy core/ORM", ("sqlalchemy/",)),
    ("psycopg driver", ("psycopg/",)),
    ("dishka DI", ("dishka/",)),
    ("FastAPI / Starlette routing", ("fastapi/", "starlette/")),
    ("uvicorn / h11 HTTP", ("uvicorn/", "h11/")),
    ("asyncio", ("asyncio/",)),
)


def _area(frames: list[str]) -> str:
    for frame in reversed(frames):
        for area, needles in AREAS:
            if any(needle in frame for needle in needles):
                return area
    return "other"


# ---------- explain ----------


def explain(label: str) -> None:
    restore()
    out = EVIDENCE / label
    out.mkdir(parents=True, exist_ok=True)
    text = psql((PERF / "explain.sql").read_text())
    (out / "explain.txt").write_text(text)
    print(text[:4000])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("up", "data", "load", "profile", "report", "analyse", "explain", "down"))
    parser.add_argument("--label", default="")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--scenarios", default="", help="comma-separated subset of perf/load.js MIX")
    parser.add_argument("--rate-scale", type=float, default=1.0)
    parser.add_argument("--strict", action="store_true", help="load: exit 99 when k6 reports a missed target")
    arguments = parser.parse_args()
    label: str = arguments.label or f"sha-{head_sha()[:7]}"
    match arguments.command:
        case "up":
            up()
        case "data":
            data()
        case "down":
            down()
        case "load":
            missed = [
                run
                for run in range(1, arguments.runs + 1)
                if one_run(
                    label=label, run=run, scenarios=arguments.scenarios, rate_scale=arguments.rate_scale, profile=False
                ).k6_exit
                == 99
            ]
            report(label)
            if missed:
                print(f"targets missed (k6 exit 99) in run(s) {missed}: see summary.md")
                if arguments.strict:
                    raise SystemExit(99)
        case "profile":
            one_run(label=label, run=1, scenarios=arguments.scenarios, rate_scale=arguments.rate_scale, profile=True)
            report(label)
            analyse_profile(label)
        case "report":
            report(label)
        case "analyse":
            analyse_profile(label)
        case "explain":
            explain(label)


if __name__ == "__main__":
    main()
