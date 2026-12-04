# CloudShop — Idealized Production Cloud Architecture

> **Scope:** Target public-cloud production architecture designed for normal load (1,000 concurrent users), 10× sale spikes (10,000 concurrent users), and 99.9% availability.

```mermaid
flowchart TB
    Users["Users / Clients (Web & Mobile)"]

    subgraph Edge["1. Edge Trust Boundary (Public Internet)"]
        Gateway["Cloud DNS + CDN + WAF / TLS Termination"]
    end

    subgraph VPC["Cloud VPC (Multi-AZ Deployment)"]
        subgraph PublicSubnet["2. Public Subnet (DMZ)"]
            ALB["Application Load Balancer (L7 Health Checks)"]
            Frontend["Frontend Web Tier (Auto-Scaled Nginx / SPA)"]
        end

        subgraph PrivateApp["3. Private App Subnet (Internal)"]
            Backend["Backend API Tier (Auto-Scaled 2..N Stateless Containers)"]
            Auth["Identity & Auth Service (OAuth2 / JWT / RBAC)"]
        end

        subgraph PrivateData["4. Private Data Subnet (Restricted)"]
            Redis["Managed Redis Cluster (Product Catalog Cache)"]
            DBPrimary["Managed PostgreSQL Primary (Orders & Inventory)"]
            DBReplica["PostgreSQL Multi-AZ Standby / Read Replica"]
        end
    end

    subgraph Platform["Cloud Platform & External Services"]
        S3["Object Storage (S3 Product Images & Invoices)"]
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

