# System Design Simulator — Implementation Write-Up

## Overview

An interactive, browser-based system design simulator built as part of the System Design Portfolio. Users drag-and-drop architecture components onto a canvas, wire them together, and run a tick-based simulation to observe how systems behave under load. The simulator teaches system design through cause-and-effect — "Does adding X visibly improve system behavior?"

**Tech:** Pure client-side JavaScript (~1900 lines) in a single Jinja2 template. No external JS dependencies. Canvas-rendered node editor with custom simulation engine. Integrated into the existing Flask app.

**Live URL:** https://sysdesign-app.yellowmushroom-5ec34deb.eastus.azurecontainerapps.io/simulator/app

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│  simulator_app.html                                                  │
│                                                                      │
│  ┌───────────┐  ┌────────────────────────────┐  ┌───────────────┐   │
│  │  Left      │  │  Canvas (HTML5 <canvas>)   │  │  Right        │   │
│  │  Sidebar   │  │  ┌─────────────────────┐   │  │  Sidebar      │   │
│  │            │  │  │ Simulation Engine    │   │  │               │   │
│  │  9 drag-   │  │  │ (tick-based loop)    │   │  │  10 scenario  │   │
│  │  gable     │  │  │                     │   │  │  buttons      │   │
│  │  component │  │  │ Node processing     │   │  │               │   │
│  │  types     │  │  │ Edge forwarding     │   │  │  Click to     │   │
│  │            │  │  │ Status evaluation   │   │  │  load & auto  │   │
│  │            │  │  └─────────────────────┘   │  │  start        │   │
│  │            │  │                            │  │               │   │
│  └───────────┘  └────────────────────────────┘  └───────────────┘   │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │  Controls Bar: Start/Pause, Reset, Reload, Undo, Traffic,     │  │
│  │  Burst, Tidy, Save, Clear                                     │  │
│  ├────────────────────────────────────────────────────────────────┤  │
│  │  Metrics Bar: Tick, Throughput, Dropped, Avg/Max Latency      │  │
│  └────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Components (9 Types)

| Component | Icon | Role | Special Behavior |
|-----------|------|------|------------------|
| **API Gateway** | 🌐 | Entry point | Can enable built-in LB, rate limiting |
| **Load Balancer** | ⚖️ | Traffic distribution | 4 algorithms: Round Robin, Least Connections, Least Load, Random |
| **App Service** | ⚙️ | Business logic | Auto-scale instances, circuit breaker |
| **Database** | 🗄️ | Persistent store | Auto-shard, hot partition (partitioning fix) |
| **Cache** | ⚡ | Fast lookup | Hit rate reduces downstream load, auto-shard, hot shard (consistent hashing fix) |
| **Queue** | 📨 | Async buffer | High intake, configurable drain rate |
| **Worker** | 👷 | Background processor | Auto-scale, circuit breaker |
| **CDN** | 🌍 | Edge cache | Hit rate reduces backend load, rate limiting |
| **Message Broker** | 📡 | Pub/Sub | Fan-out: sends full copy to ALL consumers |

---

## Simulation Engine

### Tick-Based Loop (10 ticks/second)

Each tick:

1. **Traffic Generation** — Configurable rate (10–10,000 req/s via logarithmic slider), with optional auto-burst patterns
2. **Rate Limiting** — If enabled, caps incoming and drops excess before processing
3. **Capacity Calculation** — `effective = base × instances × hot_penalty(0.3 or 1.0)`
4. **Processing** — Each node processes `min(incoming + queue, capacity/tick)`
5. **Queue Management** — Overflow enters queue (finite limit); excess is dropped
6. **Latency** — `base_latency × (1 + pressure×3 + pressure²×10)` — quadratic growth under load
7. **Auto-Scaling** — Every 1 second: scale up if load >80%, down if <40% (max 20 instances)
8. **Status** — Green (<70%), Yellow (70-95%), Red (>95% or queue near full)
9. **Forwarding** — Route traffic downstream based on node type rules
10. **Circuit Breaker** — If downstream is overloaded, trip open and stop forwarding

### Forwarding Rules

| Node Type | Forwarding Behavior |
|-----------|-------------------|
| Standard | Split evenly across downstream |
| Cache/CDN | Forward only `(1 - hit_rate)` fraction (misses) |
| Queue | Meter output at `drain_rate` |
| Message Broker | Fan-out full copy to ALL downstream |
| Load Balancer | Use selected algorithm (RR, LC, LL, Random) |
| Ratio Edges | Split by configured percentage |

### Edge Features

- **Labels**: `reads` (blue), `writes` (pink) — visual documentation
- **Ratios**: Percentage-based traffic splitting (20/50/80%) with auto-adjustment of siblings
- **Selection**: Click to select (blue highlight), Delete key to remove
- **Context menu**: Right-click for label, ratio, and delete options

---

## Scenarios (10 Challenges)

Each scenario presents a broken system with a philosophical hint. The user must diagnose and fix the problem.

| # | Codename | Concept Taught | Fix |
|---|----------|---------------|-----|
| 1 | **Iron Cascade** | DB bottleneck | Add cache |
| 2 | **Phantom Spire** | Single service bottleneck | Horizontal scaling (auto-scale + LB) |
| 3 | **Savage Eclipse** | Traffic burst spikes | Queue + Worker to absorb spikes |
| 4 | **Crimson Vortex** | Cache bottleneck | Shard cache (auto-shard) |
| 5 | **Obsidian Forge** | DB capacity limit | Shard DB (auto-shard) |
| 6 | **Solar Tempest** | Hot partition (animated 🔥) | Enable partitioning |
| 7 | **Neon Glacier** | Hot shard in cache | Enable consistent hashing |
| 8 | **Ember Monsoon** | Sync writes blocking users | Queue + Worker (async decoupling) |
| 9 | **Copper Horizon** | Read-heavy DB | Add read replica + ratio split |
| 10 | **Jade Citadel** | Uneven LB distribution | Change LB strategy to Least Load |

### Scenario Features

- **Auto-start**: Loading a scenario immediately starts the simulation
- **Auto-burst**: Scenario 3 has periodic 4× traffic spikes every 5 seconds
- **Codenames**: Two-part names from word lists (24 adjectives × 24 nouns = 576 unique)
- **Philosophical hints**: Vague, atmospheric clues (e.g., "Every chain has a link that yields first")
- **Save/Export**: Any canvas state can be saved as JSON with auto-generated codename

---

## UX Features

### Canvas Interaction
- **Drag-and-drop** components from left sidebar to canvas
- **Connect nodes**: Click output port (▸), then click anywhere on target node
- **Select nodes**: Click to select, shows inline property editor
- **Select edges**: Click to select (blue highlight), Delete key to remove
- **Move nodes**: Drag to reposition
- **Right-click**: Context menu with type-specific actions
- **Hover tooltips**: Detailed stats on nodes and edges

### Visual Feedback
- **Node colors**: Green (healthy) → Yellow (stressed) → Red (overloaded)
- **Load bar**: Horizontal bar inside each node showing current capacity usage
- **Queue count**: Live queue size display
- **Latency**: Real-time ms display per node
- **Instance/shard badge**: Blue circle with "×N" (instances) or "N⚡" (shards)
- **Hot partition pulse**: Animated red glow + breathing 🔥 badge
- **Flow particles**: Animated dots traveling along edges (colored by source status)
- **Burst indicator**: Red "⚡ BURST" in metrics bar during traffic spikes
- **Success banner**: "✅ System Healthy!" with green glow when problem is fixed

### Controls
- **Traffic slider**: Logarithmic scale, 10–10,000 req/s
- **Start/Pause**: Toggle simulation (also Space key)
- **Reset**: Clear simulation state, keep topology
- **Reload Scenario**: Reset to original scenario layout
- **Undo**: Up to 50 steps (Ctrl+Z)
- **Burst**: Manual 3-second 5× traffic spike
- **Tidy**: Auto-layout by topological depth
- **Save**: Download canvas as JSON file
- **Clear All**: Remove everything

### Keyboard Shortcuts
| Key | Action |
|-----|--------|
| Space | Start/Pause |
| R | Reset simulation |
| Ctrl+Z | Undo |
| Delete/Backspace | Delete selected or hovered item |

---

## Right-Click Actions Reference

| Node Type | Available Actions |
|-----------|------------------|
| **All nodes** | Auto-Scale/Auto-Shard, Delete |
| **API Gateway** | + Enable Load Balancer, + Rate Limit (100/200/500/s) |
| **CDN** | + Rate Limit (100/200/500/s) |
| **App Service, Worker** | + Enable Circuit Breaker |
| **Database** (hot_partition) | + Enable Partitioning |
| **Cache** (hot_shard) | + Enable Consistent Hashing |
| **LB / LB-enabled** | + Strategy picker (RR, LC, LL, Random) |
| **Edges** | Label (reads/writes), Ratio (20/50/80%), Delete |

---

## Success Detection

The celebration fires when:
1. The system previously had overloaded (red) nodes during this run
2. All **active, connected** nodes are now non-overloaded (green or yellow is fine)
3. Disconnected/orphaned nodes are excluded (prevents false positives from deleting edges)

---

## Files

| File | Purpose |
|------|---------|
| `simulator/__init__.py` | Module init |
| `simulator/routes.py` | Flask blueprint (minimal) |
| `templates/simulator_app.html` | Full simulator UI + engine (~1900 lines) |
| `templates/simulator_explain.html` | System design explanation page |
| `app.py` | Blueprint registration + view routes |
| `templates/index.html` | Featured hero card on portfolio landing page |

---

## Future Extensibility

- **Community scenarios**: `exportScenario()` / `importScenario()` functions ready for sharing
- **Codename uniqueness**: Tracked via `usedCodenames` set
- **Dynamic scenario loading**: `refreshScenarioDropdown()` supports programmatic additions
- **New component types**: Add to `COLORS`, `DEFAULTS`, palette HTML, and forwarding rules
- **New right-click actions**: Add to context menu builder and `handleCtxAction()`
