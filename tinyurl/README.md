# TinyURL — Simple Implementation

A minimal URL shortener service built with Python + Flask + SQLite.

## Architecture

```
tinyurl/
├── app.py           # Flask REST API (entry point)
├── models.py        # SQLite data layer
├── codec.py         # Short-code generation (base62)
├── cache.py         # In-memory LRU cache
└── requirements.txt
```

## Quick Start

```bash
cd tinyurl
pip install -r requirements.txt
python app.py
```

Server runs at `http://localhost:5000`.

## API

### Shorten a URL
```bash
curl -X POST http://localhost:5000/api/v1/urls \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://www.example.com/very/long/path"}'
```
Response:
```json
{ "short_url": "http://localhost:5000/aB3kZ90", "short_code": "aB3kZ90" }
```

### Custom alias
```bash
curl -X POST http://localhost:5000/api/v1/urls \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://www.example.com", "custom_alias": "mylink"}'
```

### With expiration (seconds)
```bash
curl -X POST http://localhost:5000/api/v1/urls \
  -H "Content-Type: application/json" \
  -d '{"long_url": "https://www.example.com", "ttl_seconds": 3600}'
```

### Redirect
```bash
curl -L http://localhost:5000/aB3kZ90
```

### View stats
```bash
curl http://localhost:5000/api/v1/urls/aB3kZ90/stats
```
Response:
```json
{ "short_code": "aB3kZ90", "long_url": "https://...", "clicks": 42, ... }
```

## Design Decisions

| Aspect | Choice | Why |
|---|---|---|
| DB | SQLite | Zero config, single-file; swap to Postgres for production |
| Cache | In-process LRU | No Redis dependency; demonstrates the caching layer concept |
| Code gen | MD5 + base62 truncation | Simple, collision-resistant with counter |
| Redirect | 302 | Allows accurate click tracking |
