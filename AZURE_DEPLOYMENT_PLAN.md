# Azure Deployment Plan — System Design Portfolio

## Goal
Deploy the portfolio site to Azure with real backing services, minimizing cost for a low/zero-traffic demo site.

---

## Architecture Overview

```
                          ┌─────────────────────────────┐
                          │  Azure App Service (B1)     │
    Internet ────────────►│  Flask app (all modules)    │
                          │  Linux · Python 3.12        │
                          └──────┬──────┬──────┬────────┘
                                 │      │      │
                    ┌────────────┘      │      └────────────┐
                    ▼                   ▼                   ▼
          ┌──────────────┐   ┌──────────────────┐  ┌──────────────┐
          │ Azure Cache  │   │ Azure SQL Server │  │ Azure Queue  │
          │ for Redis    │   │ (Serverless)     │  │ Storage      │
          │ (C0 - 250MB) │   │                  │  │              │
          └──────────────┘   └──────────────────┘  └──────────────┘
           - Rate limiter     - TinyURL store       - Task Queue
           - Chat presence    - Chat messages        messages
           - LRU cache        - Chat rooms
           - Hash ring state
```

---

## Service-by-Service Plan

### 1. TinyURL
| Current | Azure Target |
|---------|-------------|
| SQLite file | **Azure SQL Database (Serverless)** |
| In-memory LRU cache | **Azure Cache for Redis** |

**Changes needed:**
- Replace `sqlite3` calls in `models.py` with `pyodbc` or `SQLAlchemy` pointing to Azure SQL
- Replace `LRUCache` class in `cache.py` with Redis `GET`/`SET` with TTL
- Schema is identical — one `urls` table

### 2. Consistent Hashing
| Current | Azure Target |
|---------|-------------|
| In-memory ring | **Keep in-memory** (stateless demo) |

**Changes needed:** None — this is a stateless algorithm demo. Ring resets on restart, which is fine for a demo.

Optionally persist to Redis if you want state to survive restarts, but not required.

### 3. Rate Limiter
| Current | Azure Target |
|---------|-------------|
| In-memory token buckets | **Azure Cache for Redis** |

**Changes needed:**
- Replace `TokenBucket` / `SlidingWindowCounter` with Redis-backed counters
- Use Redis `INCR` + `EXPIRE` for sliding window, or Lua scripts for token bucket
- Demo limiter endpoint can stay in-memory (it's for the UI demo)
- Global middleware uses Redis so it works across App Service instances

### 4. Task Queue
| Current | Azure Target |
|---------|-------------|
| Python `PriorityQueue` + threads | **Azure Queue Storage** + in-process workers |

**Changes needed:**
- Replace `PriorityQueue` with Azure Queue Storage (or keep in-memory for demo since workers are simulated anyway)
- Workers stay as background threads (simulated processing)
- For a real implementation: Azure Service Bus (but overkill for a demo)

**Recommendation:** Keep in-memory for the demo. The task queue is educational — the point is seeing tasks flow through states. Azure Queue Storage adds cost with no visible benefit.

### 5. Chat
| Current | Azure Target |
|---------|-------------|
| In-memory rooms + messages | **Azure SQL** (messages table) + **Redis** (presence) |

**Changes needed:**
- Messages persisted to Azure SQL: `messages` table (id, room_id, user, text, timestamp)
- Rooms table in Azure SQL: `rooms` table (id, name, created_at)
- Presence (online users): Redis keys with TTL (`presence:{user}` → expiry 30s)
- Room membership: SQL join table or keep in Redis sets

---

## Azure Resources & Cost Estimates (Zero Usage)

| Resource | SKU / Tier | Monthly Cost (idle) | Purpose |
|----------|-----------|-------------------|---------|
| **App Service Plan** | B1 (Basic, Linux) | **$13.14** | Hosts the Flask app |
| **App Service** | (on B1 plan) | $0 (included) | The web app itself |
| **Azure SQL Database** | Serverless (GP S0) | **~$5.00*** | TinyURL + Chat storage |
| **Azure Cache for Redis** | C0 (Basic, 250MB) | **$16.37** | Cache, rate limiter, presence |
| | | | |
| **Total (idle)** | | **~$34.51/mo** | |

*\* Azure SQL Serverless auto-pauses after 1 hour of inactivity → charges only for storage (~$5/mo for minimal data). Compute is billed per-second only when active.*

### Even Cheaper Option: SQLite + Redis Only

If you skip Azure SQL and keep SQLite (it works fine on a single App Service instance):

| Resource | SKU / Tier | Monthly Cost |
|----------|-----------|-------------|
| **App Service Plan** | B1 (Basic, Linux) | **$13.14** |
| **Azure Cache for Redis** | C0 (Basic, 250MB) | **$16.37** |
| **Total** | | **~$29.51/mo** |

### Cheapest Possible: App Service Only

Keep everything in-memory / SQLite, no external services:

| Resource | SKU / Tier | Monthly Cost |
|----------|-----------|-------------|
| **App Service Plan** | F1 (Free) or B1 (Basic) | **$0 – $13.14** |
| **Total** | | **$0 – $13.14/mo** |

⚠️ Free tier (F1): 60 CPU-min/day, no custom domain, no always-on. App sleeps after inactivity.

---

## Recommended Approach: Hybrid

Use **real** Azure services where they add educational value, keep in-memory where it doesn't matter:

| Module | Strategy | Real Azure Service? |
|--------|----------|-------------------|
| **TinyURL** | Azure SQL + Redis cache | ✅ Yes — demonstrates real DB + cache |
| **Consistent Hashing** | Keep in-memory | ❌ No — stateless demo |
| **Rate Limiter** | Redis-backed globally | ✅ Yes — real distributed rate limiting |
| **Task Queue** | Keep in-memory | ❌ No — simulated workers are the point |
| **Chat** | Azure SQL + Redis presence | ✅ Yes — real persistence + presence |

**Estimated cost: ~$34.51/mo** (mostly Redis at $16 + App Service at $13)

---

## Deployment Steps

### 1. Provision Azure Resources
```bash
# Resource group
az group create --name rg-sysdesign --location eastus

# App Service Plan (B1 Linux)
az appservice plan create --name plan-sysdesign --resource-group rg-sysdesign \
    --sku B1 --is-linux

# Web App
az webapp create --name sysdesign-portfolio --resource-group rg-sysdesign \
    --plan plan-sysdesign --runtime "PYTHON:3.12"

# Azure SQL (Serverless)
az sql server create --name sql-sysdesign --resource-group rg-sysdesign \
    --admin-user sqladmin --admin-password "<password>"
az sql db create --name db-sysdesign --server sql-sysdesign \
    --resource-group rg-sysdesign --edition GeneralPurpose \
    --compute-model Serverless --auto-pause-delay 60

# Redis Cache (C0 Basic)
az redis create --name redis-sysdesign --resource-group rg-sysdesign \
    --sku Basic --vm-size c0
```

### 2. Configure App Settings
```bash
az webapp config appsettings set --name sysdesign-portfolio \
    --resource-group rg-sysdesign --settings \
    SQL_CONNECTION_STRING="Driver={ODBC Driver 18};Server=sql-sysdesign.database.windows.net;Database=db-sysdesign;Uid=sqladmin;Pwd=<password>;Encrypt=yes" \
    REDIS_HOST="redis-sysdesign.redis.cache.windows.net" \
    REDIS_PASSWORD="<access-key>" \
    REDIS_PORT="6380" \
    REDIS_SSL="true"
```

### 3. Code Changes Required
- [ ] Add `redis`, `pyodbc` (or `pymssql`) to `requirements.txt`
- [ ] Create `config.py` that reads env vars for connection strings
- [ ] Update `tinyurl/models.py` → Azure SQL (or keep SQLite)
- [ ] Update `tinyurl/cache.py` → Redis-backed cache
- [ ] Update `ratelimiter/middleware.py` → Redis-backed rate limiter
- [ ] Update `chat/store.py` → Azure SQL for messages + Redis for presence
- [ ] Add `startup.sh` for App Service startup command
- [ ] Add `.deployment` and app config for Azure

### 4. Deploy
```bash
# From project root
az webapp up --name sysdesign-portfolio --resource-group rg-sysdesign
```

---

## Resource Cleanup (to stop costs)
```bash
az group delete --name rg-sysdesign --yes --no-wait
```
This deletes everything in one command.
