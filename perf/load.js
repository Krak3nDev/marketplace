// Load scenarios of Task 5 (tasks/task5/spec.md), run by k6 in Docker (adr/0018): `make load`.
//
// Open model: every scenario is a constant-arrival-rate executor, so a slow server does not slow the arrivals
// down (no coordinated omission: a request that waits is measured as waiting). Rates are iterations per second;
// RATE_SCALE multiplies all of them (1 = the spec's target rate).
// Every measured request is tagged load:yes; the warm-up is not.
// The dataset layout (users, products per seller, password) comes from perf/dataset.sql.
import http from 'k6/http';
import crypto from 'k6/crypto';
import exec from 'k6/execution';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://t5-api:8000/api';
const SECRET = __ENV.PAYMENT_WEBHOOK_SECRET || 'load-test-only';
const PASSWORD = 'load-test-password';
const DURATION = __ENV.DURATION || '60s';
const WARMUP = __ENV.WARMUP || '10s';
const SCALE = Number(__ENV.RATE_SCALE || '1');
const SELLERS = 200;
const BUYERS = 5000;
const PER_SELLER = 50;
const PRODUCTS = SELLERS * PER_SELLER;
const CATEGORIES = 40;
const JSON_HEADERS = { 'Content-Type': 'application/json' };

// name: [iterations per second, requests per iteration, p95 target in ms]
const MIX = {
  browse_catalog: [35, 1, 200],
  categories: [5, 1, 200],
  product_page: [30, 1, 200],
  my_orders: [8, 1, 200],
  seller_stats: [3, 2, 300],
  checkout_pay: [4, 3, 500],
  login: [2, 1, 500],
  register: [0.5, 1, 500],
};
// SCENARIOS=browse_catalog,product_page runs a subset (e.g. the mix without login/register)
const ENABLED = (__ENV.SCENARIOS || Object.keys(MIX).join(',')).split(',');

function scenario(name, [rate]) {
  const perMinute = Math.max(1, Math.round(rate * SCALE * 60));
  return {
    executor: 'constant-arrival-rate',
    exec: name,
    rate: perMinute,
    timeUnit: '1m',
    duration: DURATION,
    startTime: WARMUP,
    preAllocatedVUs: Math.max(2, Math.ceil(rate * SCALE)),
    maxVUs: 200,
    tags: { load: 'yes' },
  };
}

const scenarios = {
  warmup: {
    executor: 'constant-arrival-rate',
    exec: 'warmup',
    rate: 20,
    timeUnit: '1s',
    duration: WARMUP,
    preAllocatedVUs: 5,
    maxVUs: 50,
    tags: { load: 'no' },
  },
};
const thresholds = {
  'http_req_duration{load:yes}': ['p(95)<300'],
  'http_req_failed{load:yes}': ['rate<0.01'],
  'http_reqs{load:yes}': ['count>0'],
};
for (const [name, spec] of Object.entries(MIX)) {
  if (!ENABLED.includes(name)) continue;
  scenarios[name] = scenario(name, spec);
  thresholds[`http_req_duration{scenario:${name}}`] = [`p(95)<${spec[2]}`];
  thresholds[`http_req_failed{scenario:${name}}`] = ['rate<0.01'];
  thresholds[`http_reqs{scenario:${name}}`] = ['count>0'];
  thresholds[`dropped_iterations{scenario:${name}}`] = ['count<1'];
}

export const options = {
  scenarios,
  thresholds,
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
  discardResponseBodies: false,
  noConnectionReuse: false,
};

function pick(max) {
  return 1 + Math.floor(Math.random() * max);
}

// signed-in buyers and sellers for the authenticated scenarios: perf/run.py logs them in before k6 starts, so
// their bcrypt checks are neither measured as the scenarios' latency nor inside the profile
const SESSIONS = JSON.parse(open('/data/sessions.json'));

function withSession(id, extra = {}) {
  return { headers: { Cookie: `session_id=${id}`, ...extra } };
}

function own(list) {
  return list[exec.vu.idInTest % list.length];
}

export function warmup() {
  http.get(`${BASE}/products/?limit=20&offset=${20 * Math.floor(Math.random() * 10)}`);
  http.get(`${BASE}/products/${pick(PRODUCTS)}`);
}

export function browse_catalog() {
  // most visitors stay on the first pages; some filter by category or price; a few go deep
  const page = Math.floor(30 * Math.pow(Math.random(), 3));
  const roll = Math.random();
  let query = `limit=20&offset=${page * 20}`;
  if (roll < 0.4) query += `&category_id=${8 + pick(CATEGORIES - 8)}`;
  else if (roll < 0.6) query += `&min_price=${pick(100)}&max_price=${100 + pick(300)}`;
  else if (roll < 0.65) query = `limit=20&offset=${20 * Math.floor(Math.random() * (PRODUCTS / 20))}`;
  const response = http.get(`${BASE}/products/?${query}`);
  check(response, { 'catalog 200': (r) => r.status === 200 });
}

export function categories() {
  check(http.get(`${BASE}/categories/`), { 'categories 200': (r) => r.status === 200 });
}

export function product_page() {
  check(http.get(`${BASE}/products/${pick(PRODUCTS)}`), { 'product 200': (r) => r.status === 200 });
}

export function my_orders() {
  check(http.get(`${BASE}/orders/me`, withSession(own(SESSIONS.buyers))), { 'my orders 200': (r) => r.status === 200 });
}

export function seller_stats() {
  const session = withSession(own(SESSIONS.sellers));
  check(http.get(`${BASE}/orders/stats/statuses`, session), { 'statuses 200': (r) => r.status === 200 });
  check(http.get(`${BASE}/orders/stats/daily-revenue?days=30`, session), {
    'revenue 200': (r) => r.status === 200,
  });
}

function cents(amount) {
  return Math.round(amount * 100);
}

function money(totalCents) {
  return `${Math.floor(totalCents / 100)}.${String(totalCents % 100).padStart(2, '0')}`;
}

// view a product, buy it (sometimes with the next one of the same seller), then the provider confirms the payment
export function checkout_pay() {
  const seller = 1 + Math.floor(SELLERS * Math.random());
  const first = (seller - 1) * PER_SELLER + 1 + Math.floor(Math.random() * (PER_SELLER - 2));
  const ids = Math.random() < 0.3 ? [first, first + 1] : [first];
  const session = own(SESSIONS.buyers);
  let total = 0;
  const items = [];
  for (const id of ids) {
    const product = http.get(`${BASE}/products/${id}`);
    if (!check(product, { 'cart product 200': (r) => r.status === 200 })) return;
    const view = product.json();
    const quantity = 1 + Math.floor(Math.random() * 2);
    // the domain rounds the sale price half-up to cents (Money.minus); integer cents keep JS floats out of it
    const unit = Math.floor((cents(view.price) * (100 - view.discount) + 50) / 100);
    total += unit * quantity;
    items.push({ product_id: id, quantity });
  }
  const order = http.post(`${BASE}/orders/checkout`, JSON.stringify({ items }), withSession(session, JSON_HEADERS));
  if (!check(order, { 'checkout 201': (r) => r.status === 201 })) return;
  const body = JSON.stringify({
    order_id: order.json().id,
    transaction_id: `k6-${exec.scenario.iterationInTest}-${exec.vu.idInTest}-${Date.now()}`,
    amount: money(total),
  });
  const signature = crypto.hmac('sha256', SECRET, body, 'hex');
  const paid = http.post(`${BASE}/payments/webhook`, body, {
    headers: { 'Content-Type': 'application/json', 'X-Payment-Signature': signature },
  });
  check(paid, { 'webhook 204': (r) => r.status === 204 });
}

export function login() {
  const email = Math.random() < 0.5 ? `buyer${pick(BUYERS)}@load.test` : `seller${pick(SELLERS)}@load.test`;
  const response = http.post(`${BASE}/auth/login`, JSON.stringify({ email, password: PASSWORD }), {
    headers: JSON_HEADERS,
  });
  check(response, { 'login 200': (r) => r.status === 200 });
}

export function register() {
  const n = `${exec.scenario.iterationInTest}x${exec.vu.idInTest}`;
  const body = {
    first_name: 'New',
    last_name: 'Buyer',
    email: `new-${__ENV.RUN_ID || 'run'}-${n}@load.test`,
    password: PASSWORD,
    phone: '+38050' + String(1000000 + Math.floor(Math.random() * 8999999)),
  };
  const response = http.post(`${BASE}/users/`, JSON.stringify(body), { headers: JSON_HEADERS });
  check(response, { 'register 201': (r) => r.status === 201 });
}

export function handleSummary(data) {
  return { '/out/k6-summary.json': JSON.stringify(data, null, 1) };
}
