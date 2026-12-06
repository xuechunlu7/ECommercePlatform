# CloudShop — Local Docker Compose Prototype Architecture (Report-Ready Landscape)

> **Scope:** Exact 5-container local implementation in `prototype/` using Dockerfiles and Docker Compose (no paid cloud services).

```mermaid
flowchart LR
    Browser["User Browser (localhost:8080)"]

    subgraph Host["Local Docker Host (docker-compose.yml)"]
        subgraph FrontendNet["frontend_net (Bridge)"]
            direction TB
            Nginx["nginx (:8080 exposed) - UI & LB"]
            BE1["backend-1 (:8000) - FastAPI"]
            BE2["backend-2 (:8000) - FastAPI"]
        end

        subgraph BackendNet["backend_net (internal: true)"]
            direction TB
            Redis["redis (:6379) - Cache (30s)"]
            Postgres["postgres (:5432) + pg_data Vol"]
        end

        subgraph ConfigOps["Local Config & Observability"]
            direction TB
            Env[".env (Gitignored Secrets)"]
            Logs["stdout (JSON Logs)"]
        end
    end

    Browser -->|"HTTP :8080"| Nginx
    Nginx -->|"Round-Robin + Failover"| BE1
    Nginx -->|"Round-Robin + Failover"| BE2

    BE1 -->|"Cache"| Redis
    BE2 -->|"Cache"| Redis
    BE1 -->|"SQL"| Postgres
    BE2 -->|"SQL"| Postgres

    Env -.-> BE1
    Env -.-> BE2
    BE1 -.-> Logs
    BE2 -.-> Logs
```
