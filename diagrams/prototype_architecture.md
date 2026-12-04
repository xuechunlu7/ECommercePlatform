# CloudShop — Local Docker Compose Prototype Architecture

> **Scope:** Exact 5-container local implementation in `prototype/` using Dockerfiles and Docker Compose (no paid cloud services).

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

