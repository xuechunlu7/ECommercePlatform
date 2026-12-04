# CloudShop — E-Commerce Cloud Architecture & Prototype Mapping

> **Course:** CP400V Final Project  
> **Domain:** E-Commerce System ("CloudShop")  
> **Purpose:** Shared architectural baseline aligning Phase 1 (Investigation), Phase 2 (Design & Decisions), Phase 3 (Local Docker Prototype), and Phase 4 (Security & Scalability/Failure Analysis).

---

## 1. Application Scope & Assumptions

Clearly distinguishing **project assumptions** from **textbook concepts** (Thomas Erl, *Cloud Computing: Concepts, Technology, Security & Architecture*, 2nd Ed., Chapters 13–15):

- **Application Purpose:** Online retail storefront enabling customers to browse products, manage a shopping cart, place orders, and view order history, while administrators manage catalog inventory.
- **Target Users:** Retail shoppers (Customers) and store operators (Admins).
- **Project Assumptions (Design Targets):**
  - **Normal Load:** 1,000 concurrent users (~150 requests/sec, 85% read / 15% write).
  - **Peak Load (10× Sale Event / Black Friday):** 10,000 concurrent users (~1,500 requests/sec).
  - **Availability Target:** 99.9% uptime (~8.76 hours/year max downtime).
  - **Latency Target:** p95 API response time < 300 ms for catalog reads; < 800 ms for checkout writes.
  - **Data & Storage:** ~50,000 SKUs, ~100 GB product images in object storage, ~50 GB relational transaction data growing 20 GB/year.
  - **Cloud Model:** Public Cloud (AWS-equivalent IaaS/PaaS mix, e.g., managed containers, managed PostgreSQL/Redis, managed object storage & CDN).

---

## 2. Proposed Cloud Architecture Diagram

Covers all required elements from the project specification: **Users/Clients, Internet/DNS, Load Balancing, Frontend, Backend, Databases, Object Storage, Caching, Networks & Trust Boundaries, Monitoring/Logging, and Security Components**.
An edible version of mermaid flow chart is available here (1st draft, edit if needed): https://mermaid.ai/app/projects/d9cf2cd6-2fca-47f9-be6e-cec40d9202fd/diagrams/57d67eea-63a7-4ef1-94aa-ff4b3b48c159/share/invite/eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJkb2N1bWVudElEIjoiNTdkNjdlZWEtNjNhNy00ZWYxLTk0YWEtZmY0YjNiNDhjMTU5IiwiYWNjZXNzIjoiRWRpdCIsInB1cnBvc2UiOiJzaGFyZS1pbnZpdGUiLCJpYXQiOjE3OTYzNjI2MTcsImV4cCI6MTc5ODk1NDYxN30.L9VgsJgg3CTEIookA0gcYtk12_4ZMwQ1mcGtcpo7lqc?entryPoint=share-modal

```mermaid
flowchart TB
    Users["Users / Clients (Web & Mobile)"]

    subgraph Edge["1. Edge Trust Boundary (Public Internet)"]
        Gateway["Cloud DNS + CDN + WAF / TLS Termination"]
    end

    subgraph VPC["Cloud VPC (Multi-AZ)"]
        subgraph PublicSubnet["2. Public Subnet (DMZ)"]
            ALB["Application Load Balancer (L7 Health Checks)"]
            Frontend["Frontend Web Tier (Nginx / SPA)"]
        end

        subgraph PrivateApp["3. Private App Subnet (Internal)"]
            Backend["Backend API Tier (Auto-Scaled 2..N Stateless Containers)"]
            Auth["Auth & RBAC Service (OAuth2 / JWT)"]
        end

        subgraph PrivateData["4. Private Data Subnet (Restricted)"]
            Redis["Managed Redis Cache (Product Catalog)"]
            DBPrimary["PostgreSQL Primary (Orders & Inventory)"]
            DBReplica["PostgreSQL Multi-AZ Standby / Read Replica"]
        end
    end

    subgraph Platform["Cloud Platform & External Services"]
        S3["Object Storage (S3 Product Images)"]
        Stripe["External Payment Provider (Stripe SaaS)"]
        Ops["Security & Ops (Secrets Manager / KMS, Monitoring, Logs, Backups)"]
    end

    Users --> Gateway
    Gateway -->|"Static Assets"| S3
    Gateway -->|"HTTPS Traffic"| ALB
    ALB --> Frontend
    Frontend -->|"/api/* Requests"| Backend

    Backend --> Auth
    Backend -->|"Payment API"| Stripe
    Backend -->|"Cache-Aside"| Redis
    Backend -->|"ACID Writes"| DBPrimary
    DBPrimary -->|"Replication"| DBReplica

    Backend -.->|"Secrets & Logs"| Ops
    DBPrimary -.->|"Automated Snapshots"| Ops
```

---

## 3. Mapping to Textbook Patterns (Chapters 13–15 Starter Guide)

> **Note for Member A (Phase 1):** Verify exact section numbers against your course copy of Thomas Erl (2nd Ed.), Chapters 13–15, and expand each pattern with mechanics, components, benefits, and limitations.

| Architecture Layer | Relevant Textbook Pattern Concept (Ch. 13–15) | How CloudShop Applies It |
| :--- | :--- | :--- |
| **Compute & Scalability** | Dynamic Scalability / Elastic Resource Capacity / Workload Distribution | Stateless backend containers scale horizontally across availability zones when CPU/RPS spikes during 10× sales. |
| **Traffic Management** | Load Balanced Virtual Server Instances / Cloud Balancing | L7 Load Balancer distributes HTTP traffic across healthy backend replicas and removes failed instances automatically. |
| **Data & Availability** | Redundant Storage / Failover Systems / Multi-AZ Replication | PostgreSQL Primary + Multi-AZ Standby/Read Replica ensures durable order storage and automatic failover. |
| **Performance** | Caching / Content Delivery (CDN + In-Memory Cache) | Redis caches read-heavy product catalog queries (85% reads); CDN serves product images from Object Storage. |
| **Security & Isolation** | Network Segmentation / Trust Boundaries / Resource Isolation / Zero-Trust Least Privilege | Three-tier VPC subnets (Public DMZ, Private App, Restricted Data), WAF at edge, non-root containers, KMS/Secrets Manager. |
| **Service & Deployment Model** | IaaS + PaaS Hybrid on Public Cloud | Containerized app tier (portable IaaS/CaaS) paired with managed PaaS DB, Redis, and Object Storage to reduce ops overhead. |

---

## 4. Key Architectural Decisions & Trade-offs (Phase 2 Reference)

| Decision Area | Chosen Option | Alternatives Considered | Key Trade-offs |
| :--- | :--- | :--- | :--- |
| **App Architecture** | Modular Monolith (Stateless REST API) | Full Microservices; Serverless Functions | **Pros:** Fast to build/debug, simple deployment, no distributed transaction overhead for order+inventory updates. **Cons:** Cannot scale catalog and checkout independently at extreme scale. |
| **Primary Database** | PostgreSQL (Relational) | MongoDB / DynamoDB (NoSQL) | **Pros:** Strong ACID transactions prevent overselling stock during concurrent checkout. **Cons:** Vertical/primary write scaling has higher cost than horizontally sharded NoSQL. |
| **Caching Layer** | Redis (Cache-Aside) | No cache; In-process memory cache | **Pros:** Offloads 85% read-heavy product queries; shared across stateless backend replicas. **Cons:** Cache invalidation complexity (solved via short TTL + explicit invalidation on order/product update). |
| **Reverse Proxy / LB** | Cloud ALB (Local: Nginx) | Hardware LB; DNS Round-Robin only | **Pros:** Active health checks, L7 routing, TLS termination, instant failover. **Cons:** Must itself be redundant/managed to avoid becoming a single point of failure. |
| **Payments** | External Payment SaaS API | Building custom payment processing | **Pros:** Offloads PCI-DSS cardholder scope and compliance risk. **Cons:** Transaction fees and dependency on third-party uptime. |

---

## 5. Cloud Architecture vs. Local Docker Prototype Mapping (Phase 3 Reference)

The local Docker Compose prototype in [`prototype/`](prototype/) implements a faithful, simplified subset of the cloud design without paid cloud services:

| Cloud Component | Local Prototype Equivalent | Status & Limitations |
| :--- | :--- | :--- |
| **DNS + CDN + WAF + Cloud ALB** | Single `nginx` container (`:8080`) acting as reverse proxy, static frontend server, and round-robin load balancer | **Simplified:** No real CDN edge caching, DDoS/WAF rules, or TLS certificate management (HTTP only locally). |
| **Auto-Scaled Stateless Backend Tier** | Two pinned backend containers (`backend-1`, `backend-2` running FastAPI) | **Implemented (Static):** Demonstrates stateless horizontal load balancing & instant failover (`docker compose stop backend-1`), but lacks automatic scaling based on CPU/RPS metrics. |
| **Managed Redis Cluster** | Single `redis` container (`redis:7-alpine`) on internal network | **Implemented (Single Node):** Demonstrates cache-aside (`HIT`/`MISS`) and invalidation; no Redis clustering/sentinel failover locally. |
| **Managed Multi-AZ PostgreSQL** | Single `postgres` container (`postgres:16-alpine`) with named Docker volume `pg_data` | **Implemented (Single Node):** Demonstrates ACID transactions and data persistence across restarts; no Multi-AZ replication or automated off-site backup. |
| **VPC Subnets & Trust Boundaries** | Two Docker bridge networks: `frontend_net` (Nginx ↔ Backends) and `backend_net` (`internal: true`, Backends ↔ DB/Redis) | **Implemented (Local Isolation):** DB and Redis expose zero host ports and are unreachable from `frontend_net`. |
| **Identity / Auth Service** | Lightweight HMAC-SHA256 bearer token auth + RBAC (`customer` vs `admin`) inside FastAPI | **Simplified:** Demo accounts seeded for prototype verification; production would use Cognito/Auth0/OAuth2 + MFA + bcrypt/argon2 password hashing. |
| **Object Storage (S3)** | Not deployed locally (product images use lightweight SVG/icon placeholders) | **Proposed for Cloud Only:** Avoids unnecessary local storage bloat while documented in the cloud diagram. |
| **Secrets Manager & KMS** | `.env` file (gitignored) + `.env.example` template | **Simplified:** Keeps credentials out of source control, but production requires KMS-encrypted Secrets Manager with automatic rotation. |
| **Centralized Monitoring & Logging** | Structured JSON logs to container `stdout` + `/api/health` endpoint | **Simplified:** Inspectable via `docker compose logs`; production adds Prometheus/Grafana/CloudWatch dashboards and alerting. |

Cloud shop local docker prototype architecture: 

```mermaid
flowchart TB
    Browser["User Browser (http://localhost:8080)"]

    subgraph Host["Local Docker Host (docker-compose.yml)"]
        subgraph FrontendNet["frontend_net (Bridge Network)"]
            Nginx["nginx (:8080 exposed) - Static Storefront UI & Round-Robin LB"]
            BE1["backend-1 (:8000) - FastAPI Stateless API (Non-Root)"]
            BE2["backend-2 (:8000) - FastAPI Stateless API (Non-Root)"]
        end

        subgraph BackendNet["backend_net (Internal Network - No Host Ports)"]
            Redis["redis (:6379) - Product Catalog Cache (TTL 30s)"]
            Postgres["postgres (:5432) - Products, Orders & Order Items"]
            Vol["pg_data - Persistent Named Volume"]
        end

        Env[".env File (Gitignored Secrets & Config)"]
        Logs["Container stdout (Structured JSON Logs)"]
    end

    Browser -->|"HTTP :8080"| Nginx
    Nginx -->|"Round-Robin + Failover"| BE1
    Nginx -->|"Round-Robin + Failover"| BE2

    BE1 -->|"Cache-Aside"| Redis
    BE2 -->|"Cache-Aside"| Redis
    BE1 -->|"ACID SQL"| Postgres
    BE2 -->|"ACID SQL"| Postgres
    Postgres --- Vol

    Env -.->|"Env Vars"| BE1
    Env -.->|"Env Vars"| BE2
    BE1 -.->|"docker compose logs"| Logs
    BE2 -.->|"docker compose logs"| Logs
```


See the prototype architecture: 
https://mermaid.ai/app/projects/d9cf2cd6-2fca-47f9-be6e-cec40d9202fd/diagrams/689b0426-a8ff-43d2-b419-fb5eeb233420/share/invite/eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJkb2N1bWVudElEIjoiNjg5YjA0MjYtYThmZi00M2QyLWI0MTktZmI1ZWViMjMzNDIwIiwiYWNjZXNzIjoiRWRpdCIsInB1cnBvc2UiOiJzaGFyZS1pbnZpdGUiLCJpYXQiOjE3OTYzNjI3NjcsImV4cCI6MTc5ODk1NDc2N30.P3fMsbiiEsjQluM97NDIdFJa1AdsoQTMf_EuGJPDW3Y?entryPoint=share-modal

---

## 6. Security & Failure Analysis Quick Reference (Phase 4 Starter)

### Implemented in Prototype vs. Proposed for Cloud (9 Security Controls)
1. **Authentication/Authorization:** Prototype implements Bearer Token Auth + RBAC (`customer` can order; only `admin` can add products). Cloud adds OAuth2/OIDC, MFA, and short-lived rotating tokens.
2. **Network Exposure & Port Restrictions:** Prototype exposes **only** Nginx port `8080`; DB (`5432`), Redis (`6379`), and backends (`8000`) are unexposed on host and segmented via `backend_net` (`internal: true`). Cloud adds VPC Security Groups, NACLs, and WAF.
3. **Container Privileges:** Prototype Dockerfiles run as non-root users (`appuser`, `nginx` unprivileged) and drop unused capabilities (`cap_drop: [ALL]`, `no-new-privileges:true`). Cloud adds Pod Security Standards / read-only rootfs.
4. **Secrets & Credentials:** Prototype uses `.env` (excluded via `.gitignore`) + `.env.example` placeholders. Cloud adds AWS Secrets Manager / HashiCorp Vault with automatic rotation.
5. **Image Vulnerabilities:** Prototype pins official minimal base images (`python:3.11-slim`, `nginx:1.27-alpine`, `postgres:16-alpine`, `redis:7-alpine`). Cloud adds signed images, private registry, and CI/CD rebuilds for security patches.
6. **Data Protection:** Prototype uses parameterized SQL queries (prevents SQL injection). Cloud adds TLS 1.3 in transit everywhere + AES-256 KMS encryption at rest for DB, backups, and object storage.
7. **Logging/Monitoring:** Prototype outputs structured JSON logs to `stdout` and provides `/api/health`. Cloud adds centralized SIEM, CloudWatch/ELK, and anomaly alerting.
8. **Backup/Recovery:** Prototype uses named Docker volume `pg_data` (survives container recreation). Cloud adds automated daily snapshots, WAL Point-in-Time Recovery (PITR), and cross-region replication.
9. **Resource Isolation:** Prototype sets `cpus` and `mem_limit` caps in `docker-compose.yml` to mitigate noisy-neighbor/DoS exhaustion. Cloud adds Kubernetes/ECS quotas and multi-tenant VPC isolation.

### 5 Required Scalability & Failure Scenarios
1. **10× Traffic Spike:** Auto-Scaling Group expands backend replicas; CDN & Redis absorb 85% read traffic; read replicas offload catalog queries; rate limiting protects checkout.
2. **Backend Instance Fails:** Nginx/ALB health checks (`max_fails=2 fail_timeout=10s`) immediately stop routing to the failed container; stateless design means zero lost user state. *(Directly demonstrable in the prototype via `docker compose stop backend-1`!)*
3. **Database Unavailable:** Multi-AZ standby auto-promotes (RTO ~60s); catalog browsing degrades gracefully via Redis cache while checkout returns clean HTTP `503` with retry guidance.
4. **Container Compromised:** Non-root user, `cap_drop: ALL`, and `internal` network limit blast radius; incident response isolates/terminates container, rotates credentials in Secrets Manager, and redeploys clean immutable image.
5. **Host/Node Unavailable:** Multi-AZ orchestration reschedules containers onto healthy nodes in surviving AZs while ALB drains unhealthy targets automatically.

