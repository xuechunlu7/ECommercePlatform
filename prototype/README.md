# CloudShop — Local Docker Compose Prototype

A simplified, working local prototype for the **CP400V Final Project (E-Commerce Cloud Architecture)**. It demonstrates multi-container service communication, reverse-proxy load balancing across stateless backend replicas, Redis cache-aside caching, PostgreSQL data persistence, RBAC authentication, and container/network security hardening—without requiring paid cloud infrastructure.

---

## 1. Container Topology

| Service | Image / Build | Exposed Host Port | Docker Networks | Role |
| :--- | :--- | :--- | :--- | :--- |
| `nginx` | Custom (`nginxinc/nginx-unprivileged:1.27-alpine`) | `8080:8080` | `frontend_net` | Reverse proxy, round-robin load balancer, and static storefront UI |
| `backend-1` | Custom (`python:3.11-slim` + FastAPI) | None | `frontend_net`, `backend_net` | Stateless REST API instance #1 |
| `backend-2` | Custom (`python:3.11-slim` + FastAPI) | None | `frontend_net`, `backend_net` | Stateless REST API instance #2 |
| `postgres` | `postgres:16-alpine` | None | `backend_net` (`internal`) | Relational DB for products, orders, and inventory (persisted via `pg_data` volume) |
| `redis` | `redis:7-alpine` | None | `backend_net` (`internal`) | In-memory product catalog cache (`CACHE_TTL_SECONDS=30`) |

---

## 2. Prerequisites & Setup

- **Docker Desktop** (or Docker Engine with Docker Compose v2)

### Start the Prototype

```bash
cd prototype
cp .env.example .env
docker compose up --build -d
```

> **Security Note:** `.env` is excluded via `.gitignore`. Never commit real credentials or secrets.

Verify all 5 containers are healthy:

```bash
docker compose ps
```

Open the storefront in your browser: **http://localhost:8080**

---

## 3. Verification & Demo Walkthrough

### A. Load Balancing & Redis Cache-Aside
1. Open **http://localhost:8080** and observe the top telemetry bar:
   - First load shows `Redis Cache: MISS` (fetched from PostgreSQL and cached in Redis).
   - Click **Refresh Catalog** repeatedly: `Redis Cache` switches to `HIT`, and `Served By` alternates between `backend-1` and `backend-2`.
2. Or test via `curl`:
   ```bash
   for i in 1 2 3 4; do
     curl -s http://localhost:8080/api/products | grep -o '"served_by":"[^"]*","cache":"[^"]*"'
   done
   ```

### B. Authentication, RBAC & Atomic Checkout
1. Click **Login as Customer** (`customer` / `customer123`).
2. Add items to the cart and click **Place Mock Order**.
   - PostgreSQL atomically decrements product stock and records the order.
   - Redis product cache is invalidated so updated stock is immediately visible.
3. Click **Sign Out**, then **Login as Admin** (`admin` / `admin123`) to reveal the **Admin Panel** and add a new product (calling `POST /api/admin/products` as a customer returns `403 Forbidden`).

### C. Persistent Data Across Container Restarts
1. After placing an order, tear down containers (keeping the named volume):
   ```bash
   docker compose down
   docker compose up -d
   ```
2. Reload **http://localhost:8080**, log in, and confirm your **Order History** and updated stock levels are still intact.

### D. Backend Failover Demo (Optional Failure Test)
1. Stop one backend replica while the app is running:
   ```bash
   docker compose stop backend-1
   ```
2. Click **Refresh Catalog** or place another order in the browser. Nginx detects the failure (`max_fails=2`, `proxy_next_upstream`) and seamlessly routes all traffic to `backend-2` with zero downtime.
3. Restore the failed instance:
   ```bash
   docker compose start backend-1
   ```

### E. Inspecting Structured Logs
```bash
docker compose logs -f backend-1 backend-2
```

### F. Clean Teardown (Including Volume)
```bash
docker compose down -v
```

---

## 4. Security Controls Implemented vs. Proposed for Cloud

- **Implemented in Prototype:**
  - Only Nginx port `8080` is exposed to the host; `postgres`, `redis`, and backends expose zero host ports.
  - `backend_net` is marked `internal: true`, isolating DB and cache from `nginx` and external traffic.
  - Custom containers (`nginx`, `backend-1`, `backend-2`) run as **non-root** users with `cap_drop: [ALL]` and `no-new-privileges:true`.
  - CPU and memory caps (`cpus`, `mem_limit`) prevent single-container resource exhaustion.
  - Parameterized SQL queries, HMAC bearer token authentication, and role-based access control (`customer` vs `admin`).
- **Proposed for Cloud Deployment Only (Prototype Limitations):**
  - HTTPS/TLS termination, Cloud WAF/DDoS protection, and CDN + Object Storage (S3) for product media.
  - Automatic horizontal scaling (ASG/Kubernetes HPA) instead of 2 fixed replicas.
  - Managed Multi-AZ PostgreSQL replication, automated snapshots, and Redis clustering.
  - Cloud Secrets Manager / KMS encryption at rest and centralized SIEM/CloudWatch monitoring.

