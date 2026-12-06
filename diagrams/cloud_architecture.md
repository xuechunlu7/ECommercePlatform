# CloudShop — Idealized Production Cloud Architecture (Report-Ready Landscape)

> **Scope:** Target public-cloud production architecture designed for normal load (1,000 concurrent users), 10× sale spikes (10,000 concurrent users), and 99.9% availability.

```mermaid
flowchart LR
    Users["Users / Clients (Web & Mobile)"]

    subgraph Edge["1. Edge (Public Internet)"]
        direction TB
        Gateway["Cloud DNS + CDN + WAF / TLS"]
        S3["Object Storage (S3 Images)"]
    end

    subgraph VPC["Cloud VPC (Multi-AZ Deployment)"]
        subgraph PublicSubnet["2. Public Subnet (DMZ)"]
            direction TB
            ALB["Application Load Balancer"]
            Frontend["Frontend Tier (Nginx / SPA)"]
        end

        subgraph PrivateApp["3. Private App Subnet"]
            direction TB
            Backend["Backend API (Auto-Scaled 2..N)"]
            Auth["Auth & RBAC (OAuth2 / JWT)"]
        end

        subgraph PrivateData["4. Private Data Subnet"]
            direction TB
            Redis["Managed Redis Cache"]
            DBPrimary["PostgreSQL Primary"]
            DBReplica["Multi-AZ Standby / Replica"]
        end
    end

    subgraph Platform["External & Cloud Ops"]
        direction TB
        Stripe["Stripe Payment (SaaS)"]
        Ops["Secrets / KMS, Logs & Backups"]
    end

    Users --> Gateway
    Gateway -->|"Static Assets"| S3
    Gateway -->|"HTTPS"| ALB
    ALB --> Frontend
    Frontend -->|"/api/*"| Backend

    Backend --> Auth
    Backend -->|"Cache"| Redis
    Backend -->|"ACID SQL"| DBPrimary
    DBPrimary -->|"Sync"| DBReplica

    Backend -->|"Payment"| Stripe
    Backend -.->|"Secrets & Logs"| Ops
    DBPrimary -.->|"Snapshots"| Ops
```
