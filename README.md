# CloudShop — E-Commerce Cloud Architecture & Local Prototype (CP400V)

This repository contains the cloud architecture design, diagrams, and working local **Docker Compose** prototype for **CloudShop**, an e-commerce platform developed for the **CP400V Final Project**.

---

## 1. Repository Structure

```text
.
├── README.md                                   # Project overview, setup, and verification guide
├── ARCHITECTURE.md                             # Cloud architecture design, trade-offs, and cloud-vs-prototype mapping
├── diagrams/
│   ├── cloud_architecture_report.png           # Proposed production public-cloud architecture (Multi-AZ)
│   ├── prototype_architecture_report.png       # Local 5-container Docker Compose prototype topology
│   ├── cloud_architecture.md                   # Mermaid source for cloud architecture
│   └── prototype_architecture.md               # Mermaid source for prototype architecture
└── prototype/
    ├── docker-compose.yml                      # 5-service Compose stack, 2 networks, healthchecks, resource caps
    ├── .env.example                            # Safe placeholder environment variables (never commit real .env)
    ├── README.md                               # Detailed prototype notes
    ├── db/init.sql                             # PostgreSQL schema (products, orders, order_items) + 15 seeded products
    ├── backend/                                # Stateless FastAPI service (non-root Dockerfile + app/main.py)
    └── nginx/                                  # Unprivileged Nginx reverse proxy, round-robin LB, and storefront UI
```

---

## 2. Prototype Container Topology

| Service | Image / Build | Host Port | Docker Networks | Role |
| :--- | :--- | :--- | :--- | :--- |
| `nginx` | `nginxinc/nginx-unprivileged:1.27-alpine` | `8080:8080` | `frontend_net` | Static storefront UI, reverse proxy, round-robin LB & failover |
| `backend-1` | `python:3.11-slim` (FastAPI, non-root `appuser`) | None | `frontend_net`, `backend_net` | Stateless REST API replica #1 (RBAC auth, caching, ACID checkout) |
| `backend-2` | `python:3.11-slim` (FastAPI, non-root `appuser`) | None | `frontend_net`, `backend_net` | Stateless REST API replica #2 |
| `postgres` | `postgres:16-alpine` | None | `backend_net` (`internal`) | Relational DB persisted on named volume `pg_data` |
| `redis` | `redis:7-alpine` | None | `backend_net` (`internal`) | Product catalog cache-aside layer (TTL 30s, 64 MB LRU) |

---

## 3. Prerequisites & Setup

- **Docker Desktop** (or Docker Engine with Docker Compose v2)

### Start the Stack

```bash
cd prototype
cp .env.example .env
docker compose up --build -d
```

> **Security Note:** `.env` is excluded via `.gitignore`. Only `.env.example` placeholder values are stored in this repository—never commit real credentials.

Confirm all 5 containers report `Up (healthy)` and that only `nginx` exposes host port `8080`:

```bash
docker compose ps
```

Open the CloudShop storefront in a browser: **http://localhost:8080**

---

## 4. Verification Instructions

### 1. Load Balancing & Redis Cache-Aside
1. Open **http://localhost:8080** and observe the live telemetry bar at the top of the storefront:
   - Initial load displays `Redis Cache: MISS` (15 seeded products fetched from PostgreSQL and cached in Redis for 30 seconds).
   - Click **Refresh Catalog** repeatedly: `Redis Cache` switches to `HIT`, and `Served By` alternates between `backend-1` and `backend-2`.
2. Optional CLI verification:
   ```bash
   for i in 1 2 3 4; do
     curl -s http://localhost:8080/api/products | grep -o '"served_by":"[^"]*","cache":"[^"]*"'
   done
   ```

### 2. Authentication, RBAC & Atomic Checkout
1. Click **Login as Customer** (`customer` / `customer123`), add items to the cart, and click **Place Mock Order**.
   - PostgreSQL atomically decrements inventory and saves the order in `orders` and `order_items`.
   - Redis product cache is invalidated immediately so updated stock counts appear on refresh.
2. Click **Sign Out**, then **Login as Admin** (`admin` / `admin123`) to access the RBAC-protected **Admin Panel** and add a new product (`POST /api/admin/products` returns `403 Forbidden` for customer accounts).

### 3. Persistent Data Across Container Restarts
1. Tear down and recreate containers **without** deleting the named volume:
   ```bash
   docker compose down
   docker compose up -d
   ```
2. Reload **http://localhost:8080** and sign in to verify that previous **Order History** and updated stock levels remain intact via the `pg_data` volume.

### 4. Backend Failover Demonstration (Optional Failure Test)
1. Stop one backend replica while the storefront is running:
   ```bash
   docker compose stop backend-1
   ```
2. Click **Refresh Catalog** or place another order in the browser. Nginx detects the failed upstream (`max_fails=2`, `proxy_next_upstream`) and seamlessly routes all traffic to `backend-2` with zero downtime.
3. Restore the stopped container:
   ```bash
   docker compose start backend-1
   ```

### 5. Structured Application Logs
Inspect structured JSON logs (excluding periodic `/api/health` probes):

```bash
docker compose logs --tail=20 backend-1 backend-2 | grep -v "/api/health"
```

### 6. Clean Teardown (Resets Database Volume)

```bash
docker compose down -v
```

---

## 5. Prototype Scope vs. Proposed Cloud Architecture

This local prototype validates core service communication, stateless round-robin load balancing, failover, Redis cache-aside caching, PostgreSQL ACID persistence, RBAC, non-root containers (`cap_drop: ALL`, `no-new-privileges`), CPU/memory caps, and internal network isolation (`backend_net: internal: true`). Cloud-only capabilities—such as HTTPS/TLS, WAF, CDN + Object Storage (S3), metric-driven auto-scaling, Multi-AZ PostgreSQL failover, Stripe payment integration, Secrets Manager, and centralized SIEM monitoring—are documented in [ARCHITECTURE.md](ARCHITECTURE.md).
