# TinyURL — System Design Script

---

## 1. Clarify Requirements (2–3 min)

### Functional Requirements
- **Shorten**: Given a long URL, generate a unique short URL
- **Redirect**: Given a short URL, redirect to the original long URL
- **Custom aliases** (optional): Users can pick a custom short link
- **Expiration** (optional): Links expire after a configurable TTL

### Non-Functional Requirements
- **High availability** — reads (redirects) must always work
- **Low latency** — redirect in < 10 ms (p99)
- **Eventual consistency** is acceptable (short delay before a new link works everywhere)
- **Durability** — once created, a URL mapping must not be lost

### Traffic & Scale Estimates
| Metric | Value |
|---|---|
| New URLs / day | ~100 M |
| Read : Write ratio | 100 : 1 → 10 B redirects / day |
| Writes / sec | ~1,200 |
| Reads / sec | ~120,000 |
| Storage per record | ~500 B (short code + long URL + metadata) |
| Storage / year | ~100 M × 365 × 500 B ≈ **18 TB / year** |
| URL length | 7-char base-62 → 62^7 ≈ 3.5 trillion unique keys |

---

## 2. API Design (2 min)

```
POST /api/v1/urls
  Body: { "long_url": "https://...", "custom_alias": "my-link", "ttl_seconds": 86400 }
  Response 201: { "short_url": "https://tinyurl.com/aB3kZ9x" }

GET /{short_code}
  Response 301/302 → Location: <long_url>
  (301 = permanent, cacheable; 302 = temporary, better analytics)

DELETE /api/v1/urls/{short_code}
  Response 204
```

### Rate Limiting
- Per-user/IP limit on creation (e.g., 100 URLs/min) to prevent abuse.

---

## 3. High-Level Design (3 min)

```
                        ┌────────────┐
         Client ──────► │   API GW   │ (rate limit, auth, TLS termination)
                        │  / LB      │
                        └─────┬──────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        ┌──────────┐   ┌──────────┐   ┌──────────┐
        │  App Svc  │   │  App Svc  │   │  App Svc  │  (stateless)
        └─────┬────┘   └─────┬────┘   └─────┬────┘
              │               │               │
              ▼               ▼               ▼
        ┌─────────────────────────────────────────┐
        │              Cache (Redis)              │  ← hot short-codes
        └─────────────────┬───────────────────────┘
                          │  cache miss
                          ▼
        ┌─────────────────────────────────────────┐
        │           Database (sharded)            │
        │   key: short_code → long_url, metadata  │
        └─────────────────────────────────────────┘
```

**Write path**: Client → API GW → App Service → generate short code → write DB → return  
**Read path**: Client → API GW → App Service → check Cache → (miss?) → DB → populate cache → 301 redirect

---

## 4. Data Model (2 min)

### URL Table

| Column | Type | Notes |
|---|---|---|
| short_code | VARCHAR(7) | **Primary key**, indexed |
| long_url | TEXT | Original URL (max ~2 KB) |
| user_id | BIGINT | Owner (nullable for anonymous) |
| created_at | TIMESTAMP | Creation time |
| expires_at | TIMESTAMP | NULL = never expires |

### User Table (if auth required)

| Column | Type |
|---|---|
| user_id | BIGINT PK |
| email | VARCHAR |
| api_key_hash | VARCHAR |

### DB Choice
- **SQL (MySQL/Postgres)**: Strong consistency, easy to shard by `short_code`
- **NoSQL (DynamoDB/Cassandra)**: Better write throughput at scale, natural key-value fit

Either works; key-value access pattern favors **NoSQL** at extreme scale.

---

## 5. Short Code Generation — Deep Dive (5 min)

### Option A: Hash + Truncate
1. Hash the long URL: `MD5(long_url)` → 128-bit hex
2. Take first 7 chars of base-62 encoding
3. On collision → append user_id or counter, re-hash

**Pros**: Deterministic (same URL → same code), simple  
**Cons**: Collision handling needed, extra DB check

### Option B: Pre-generated Key Service (Preferred ✅)
1. Offline worker pre-generates unique 7-char base-62 keys
2. Stores them in a **Key DB** with two tables: `unused_keys`, `used_keys`
3. App service fetches a batch (e.g., 1,000) into memory
4. On write request → pop a key from local batch, assign it

```
  ┌─────────────┐      batch of 1000 keys       ┌──────────────┐
  │  App Server  │ ◄──────────────────────────── │  Key Service │
  │  (in-memory  │                               │  (Key DB)    │
  │   key pool)  │                               └──────────────┘
  └─────────────┘
```

**Pros**: No collision, no DB read-before-write, fast  
**Cons**: Some keys wasted if server crashes (acceptable — key space is huge)

### Option C: Auto-Increment ID + Base-62
1. Use a distributed ID generator (Snowflake / DB auto-increment)
2. Convert ID to base-62 string

**Pros**: Simple, no collisions  
**Cons**: Predictable/sequential URLs (security concern)

---

## 6. Detailed Component Design (5 min)

### 6.1 Cache Layer (Redis)
- **Policy**: LRU eviction
- **TTL**: Match URL expiration or default 24 h
- **Size**: Top 20% of URLs likely serve 80% of traffic
  - 20% of 100M URLs × 500 B ≈ **10 GB** → fits in a single Redis instance
- **Read path**: `GET short_code` → cache hit? return. Miss? query DB, write-back to cache.

### 6.2 Database Sharding
- **Shard key**: `hash(short_code) % N`
- Consistent hashing for easy rebalancing
- Each shard has a primary + replica(s)

### 6.3 Redirect Logic
```
GET /{short_code}

1. Validate short_code format (a-zA-Z0-9, len ≤ 7)
2. Check cache → hit? return 301
3. Query DB → found?
     a. Yes → populate cache, return 301 with Location header
     b. No  → return 404
4. (Async) Log analytics event: { short_code, timestamp, ip, user_agent }
```

### 6.4 Analytics (fire-and-forget)
- On each redirect, push event to **Kafka / SQS**
- Consumer writes to analytics store (ClickHouse / BigQuery)
- Dashboard shows: click count, geo, device, referrer

---

## 7. Scalability & Performance (3 min)

| Layer | Scaling Strategy |
|---|---|
| **API Gateway / LB** | Horizontal — managed (AWS ALB / Nginx) |
| **App Servers** | Stateless → auto-scale on CPU / RPS |
| **Cache** | Redis Cluster with read replicas |
| **Database** | Shard by short_code; read replicas for redirects |
| **Key Service** | Replicate Key DB; each app grabs a disjoint batch |
| **Analytics** | Kafka partitions + consumer groups |

### Bottleneck Analysis
- **Writes (1.2 K/s)**: Well within a single DB shard; scale is easy
- **Reads (120 K/s)**: Cache absorbs 90%+; DB sees ~12 K/s → 3–4 shards sufficient
- **Hot keys** (viral links): Cache handles it; can add local in-process cache (e.g., Guava/Caffeine) for ultra-hot keys

---

## 8. Reliability & Fault Tolerance (2 min)

- **Database replication**: Primary-replica per shard; auto-failover
- **Cache failure**: App falls back to DB directly (higher latency, not downtime)
- **Key Service failure**: Each app server holds a local batch; can survive minutes without Key Service
- **Multi-region**: Deploy in 2+ regions; DNS-based routing (Route 53 / Cloudflare)
- **Data backup**: Daily snapshots + WAL/binlog streaming to S3

---

## 9. Additional Considerations (2 min)

### Security
- Validate and sanitize input URLs (prevent open-redirect attacks, XSS payloads)
- Malware/phishing scanning on submission (Google Safe Browsing API)
- Rate limiting per API key / IP

### Expiration / Cleanup
- Lazy deletion: Check `expires_at` on read; return 404 if expired
- Background job: Sweep expired entries nightly, move to archive/cold storage

### Custom Aliases
- Same flow but user-provided code replaces generated code
- Check uniqueness in DB before confirming
- Reserve offensive / reserved words (blocklist)

### 301 vs 302
| Code | Meaning | Trade-off |
|---|---|---|
| 301 | Permanent redirect | Browser caches → fewer hits to server, but lose analytics |
| 302 | Temporary redirect | Every request hits server → accurate analytics |

Use **302** if analytics matter; **301** if reducing server load matters.

---

## 10. Summary Diagram

```
┌──────────┐     POST /urls      ┌──────────┐    key batch    ┌─────────────┐
│  Client   │ ──────────────────► │  App Svc  │ ◄───────────── │ Key Service  │
│           │                     │           │                └─────────────┘
│           │  GET /{code}        │           │
│           │ ──────────────────► │           │
│ ◄─────────│ 302 Location:...   │           │
└──────────┘                     └─────┬─────┘
                                       │
                            ┌──────────┴──────────┐
                            ▼                     ▼
                     ┌────────────┐        ┌────────────┐
                     │   Redis    │        │  Database   │
                     │   Cache    │        │  (sharded)  │
                     └────────────┘        └────────────┘
                                                  │
                                           ┌──────┴──────┐
                                           ▼             ▼
                                     ┌──────────┐  ┌──────────┐
                                     │ Shard 1  │  │ Shard N  │
                                     └──────────┘  └──────────┘
```

---

## Quick Review Checklist

- [x] Requirements clarified (functional + non-functional)
- [x] Back-of-envelope math (QPS, storage, key space)
- [x] API design
- [x] High-level architecture
- [x] Data model
- [x] Key generation deep dive (3 options, recommended one)
- [x] Caching strategy
- [x] Database sharding
- [x] Redirect flow
- [x] Analytics pipeline
- [x] Scalability & bottleneck analysis
- [x] Reliability & fault tolerance
- [x] Security & edge cases
