"""Tests for all system design modules."""
import time
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))


# ══════════════════════════════════════════════════════════
# TinyURL
# ══════════════════════════════════════════════════════════
def test_tinyurl_codec():
    from tinyurl.codec import generate_code
    c1 = generate_code("https://example.com")
    c2 = generate_code("https://example.com")
    assert len(c1) == 7, f"Expected 7 chars, got {len(c1)}"
    assert c1 != c2, "Codes should be unique even for same URL"
    assert c1.replace("0", "").isalnum(), "Code should be alphanumeric"
    print("  ✓ tinyurl codec")


def test_tinyurl_cache():
    from tinyurl.cache import LRUCache
    cache = LRUCache(capacity=3)
    cache.put("a", "1")
    cache.put("b", "2")
    cache.put("c", "3")
    assert cache.get("a") == "1"
    cache.put("d", "4")  # should evict "b" (LRU)
    assert cache.get("b") is None, "b should have been evicted"
    assert cache.get("d") == "4"
    assert cache.size() == 3
    print("  ✓ tinyurl LRU cache")


# ══════════════════════════════════════════════════════════
# Consistent Hashing
# ══════════════════════════════════════════════════════════
def test_chashing_ring():
    from chashing.ring import ConsistentHashRing
    ring = ConsistentHashRing(vnodes=100)
    ring.add_node("server-1")
    ring.add_node("server-2")
    ring.add_node("server-3")

    # Key should map to a node
    node = ring.get_node("user:123")
    assert node in ["server-1", "server-2", "server-3"]

    # Same key = same node (deterministic)
    assert ring.get_node("user:123") == node

    # Replication returns distinct nodes
    replicas = ring.get_nodes_for_key("user:123", replicas=3)
    assert len(replicas) == 3
    assert len(set(replicas)) == 3, "Replicas should be distinct"

    # Distribution should be roughly even
    dist = ring.get_distribution()
    for count in dist.values():
        assert count > 1000, f"Expected >1000 keys per node, got {count}"

    print("  ✓ consistent hashing ring")


def test_chashing_add_remove():
    from chashing.ring import ConsistentHashRing
    ring = ConsistentHashRing(vnodes=50)
    ring.add_node("A")
    ring.add_node("B")
    key_before = ring.get_node("test-key")

    ring.add_node("C")
    # Some keys may remap, but our specific key might stay
    assert ring.get_node("test-key") in ["A", "B", "C"]

    ring.remove_node("C")
    assert ring.get_node("test-key") == key_before, "Key should map back after removing C"
    print("  ✓ consistent hashing add/remove")


# ══════════════════════════════════════════════════════════
# Rate Limiter
# ══════════════════════════════════════════════════════════
def test_token_bucket():
    from ratelimiter.limiter import TokenBucket
    tb = TokenBucket(rate=10.0, capacity=3)

    # Should allow 3 burst requests
    for i in range(3):
        r = tb.allow()
        assert r["allowed"], f"Request {i+1} should be allowed"

    # 4th should be rejected
    r = tb.allow()
    assert not r["allowed"], "4th request should be rejected"
    assert r["retry_after"] > 0

    # After waiting, should refill
    time.sleep(0.15)
    r = tb.allow()
    assert r["allowed"], "Should be allowed after refill"
    print("  ✓ token bucket rate limiter")


def test_sliding_window():
    from ratelimiter.limiter import SlidingWindowCounter
    sw = SlidingWindowCounter(limit=2, window_seconds=0.5)

    assert sw.allow()["allowed"]
    assert sw.allow()["allowed"]
    assert not sw.allow()["allowed"], "3rd should be rejected (limit=2)"

    time.sleep(0.6)
    assert sw.allow()["allowed"], "Should allow after window passes"
    print("  ✓ sliding window rate limiter")


# ══════════════════════════════════════════════════════════
# Task Queue
# ══════════════════════════════════════════════════════════
def test_task_queue():
    from taskqueue.queue import TaskQueue
    q = TaskQueue()

    # Submit tasks with different priorities
    t1 = q.submit("email", {}, priority=5)
    t2 = q.submit("report", {}, priority=1)  # higher priority

    assert t1.status == "pending"
    assert q.get_queue_size() == 2

    # Poll should return highest priority first
    task = q.poll("worker-1")
    assert task.id == t2.id, "Should get priority-1 task first"
    assert task.status == "processing"

    # Complete it
    q.complete(task.id, "done")
    assert q.get_task(task.id).status == "completed"

    # Stats
    stats = q.get_stats()
    assert stats["completed"] == 1
    assert stats["queue_depth"] == 1
    print("  ✓ task queue")


def test_task_retry():
    from taskqueue.queue import TaskQueue
    q = TaskQueue()
    t = q.submit("email", {})
    q.poll("w1")

    # Fail it — should re-enqueue
    q.fail(t.id, "error")
    assert q.get_task(t.id).status == "pending"
    assert q.get_task(t.id).retries == 1
    assert q.get_queue_size() == 1

    # Fail 2 more times — should be permanently failed
    q.poll("w1")
    q.fail(t.id, "error")
    q.poll("w1")
    q.fail(t.id, "error")
    assert q.get_task(t.id).status == "failed"
    assert q.get_task(t.id).retries == 3
    print("  ✓ task queue retries")


# ══════════════════════════════════════════════════════════
# Chat
# ══════════════════════════════════════════════════════════
def test_chat_rooms():
    from chat.store import ChatStore
    store = ChatStore()

    rooms = store.list_rooms()
    assert len(rooms) == 3, "Should have 3 default rooms"
    names = {r["name"] for r in rooms}
    assert "General" in names

    # Create room
    room = store.create_room("Test Room")
    assert room.id == "test-room"
    assert len(store.list_rooms()) == 4
    print("  ✓ chat rooms")


def test_chat_messages():
    from chat.store import ChatStore
    store = ChatStore()

    msg = store.send_message("general", "alice", "hello!")
    assert msg is not None
    assert msg.text == "hello!"
    assert msg.user == "alice"

    msgs = store.get_messages("general")
    assert len(msgs) == 1
    assert msgs[0]["text"] == "hello!"

    # Presence
    assert "alice" in store.get_online_users(timeout=30)
    print("  ✓ chat messages & presence")


# ══════════════════════════════════════════════════════════
# Caching
# ══════════════════════════════════════════════════════════
def test_cache_policies():
    from caching.cache import LRUCache, LFUCache, FIFOCache, RandomCache, TTLCache

    # LRU
    lru = LRUCache(3)
    lru.put("a", "1"); lru.put("b", "2"); lru.put("c", "3")
    lru.get("a")  # touch a
    lru.put("d", "4")  # evict b (least recently used)
    assert lru.get("b") is None
    assert lru.get("a") == "1"

    # LFU
    lfu = LFUCache(3)
    lfu.put("a", "1"); lfu.put("b", "2"); lfu.put("c", "3")
    lfu.get("a"); lfu.get("a"); lfu.get("b")  # a=3, b=2, c=1
    lfu.put("d", "4")  # evict c (least frequent)
    assert lfu.get("c") is None
    assert lfu.get("a") == "1"

    # FIFO
    fifo = FIFOCache(3)
    fifo.put("a", "1"); fifo.put("b", "2"); fifo.put("c", "3")
    fifo.put("d", "4")  # evict a (oldest)
    assert fifo.get("a") is None
    assert fifo.get("b") == "2"

    # TTL
    ttl = TTLCache(3, ttl=0.2)
    ttl.put("a", "1")
    assert ttl.get("a") == "1"
    time.sleep(0.3)
    assert ttl.get("a") is None, "Should expire after TTL"

    print("  ✓ cache eviction policies (LRU, LFU, FIFO, TTL)")


def test_cache_manager():
    from caching.cache import CacheManager
    mgr = CacheManager()
    result = mgr.lookup("key:0")
    assert "lru" in result["results"]
    assert "lfu" in result["results"]

    # Second lookup should be a hit
    result2 = mgr.lookup("key:0")
    assert result2["results"]["lru"]["hit"] is True

    stats = mgr.get_stats()
    assert stats["lru"]["hits"] == 1
    assert stats["lru"]["misses"] == 1
    print("  ✓ cache manager")


# ══════════════════════════════════════════════════════════
# Load Balancer
# ══════════════════════════════════════════════════════════
def test_lb_round_robin():
    from loadbalancer.balancer import LoadBalancer
    lb = LoadBalancer()
    lb.add_server("s1")
    lb.add_server("s2")
    lb.add_server("s3")

    results = [lb.round_robin().name for _ in range(6)]
    assert results == ["s1", "s2", "s3", "s1", "s2", "s3"], f"Got {results}"
    print("  ✓ load balancer round robin")


def test_lb_health():
    from loadbalancer.balancer import LoadBalancer
    lb = LoadBalancer()
    lb.add_server("s1")
    lb.add_server("s2")
    lb.set_health("s1", False)

    for _ in range(5):
        server = lb.round_robin()
        assert server.name == "s2", "Should only route to healthy server"
    print("  ✓ load balancer health checks")


def test_lb_no_duplicates():
    from loadbalancer.balancer import LoadBalancer
    lb = LoadBalancer()
    lb.add_server("s1")
    lb.add_server("s1")  # duplicate
    assert len(lb.servers) == 1, "Should not add duplicate"
    print("  ✓ load balancer no duplicates")


def test_lb_simulate():
    from loadbalancer.balancer import LoadBalancer
    lb = LoadBalancer()
    lb.add_server("s1")
    lb.add_server("s2")
    result = lb.simulate_batch("round_robin", 100)
    assert result["count"] == 100
    assert sum(result["distribution"].values()) == 100
    # Round robin should be perfectly even
    assert result["distribution"]["s1"] == 50
    assert result["distribution"]["s2"] == 50
    print("  ✓ load balancer simulation")


# ══════════════════════════════════════════════════════════
# Flask App Integration
# ══════════════════════════════════════════════════════════
def test_flask_app():
    from app import create_app
    app = create_app()
    client = app.test_client()

    # Test auth required
    r = client.get("/")
    assert r.status_code == 401, "Should require auth"

    # Test with auth
    import base64
    creds = base64.b64encode(b"sysdesign:sysdesign").decode()
    headers = {"Authorization": f"Basic {creds}"}

    r = client.get("/", headers=headers)
    assert r.status_code == 200

    # Test a few pages
    for path in ["/tinyurl/app", "/chashing/app", "/ratelimiter/app",
                 "/taskqueue/app", "/chat/app", "/caching/app", "/loadbalancer/app"]:
        r = client.get(path, headers=headers)
        assert r.status_code == 200, f"{path} returned {r.status_code}"

    # Test TinyURL API
    r = client.post("/tinyurl/api/urls", headers=headers,
                    json={"long_url": "https://example.com"})
    assert r.status_code == 201
    data = r.get_json()
    assert "short_code" in data

    print("  ✓ flask app integration")


# ══════════════════════════════════════════════════════════
# Runner
# ══════════════════════════════════════════════════════════
if __name__ == "__main__":
    tests = [
        ("TinyURL", [test_tinyurl_codec, test_tinyurl_cache]),
        ("Consistent Hashing", [test_chashing_ring, test_chashing_add_remove]),
        ("Rate Limiter", [test_token_bucket, test_sliding_window]),
        ("Task Queue", [test_task_queue, test_task_retry]),
        ("Chat", [test_chat_rooms, test_chat_messages]),
        ("Caching", [test_cache_policies, test_cache_manager]),
        ("Load Balancer", [test_lb_round_robin, test_lb_health, test_lb_no_duplicates, test_lb_simulate]),
        ("Flask App", [test_flask_app]),
    ]

    passed = 0
    failed = 0
    for group, fns in tests:
        print(f"\n{'─'*40}")
        print(f"  {group}")
        print(f"{'─'*40}")
        for fn in fns:
            try:
                fn()
                passed += 1
            except Exception as e:
                print(f"  ✗ {fn.__name__}: {e}")
                failed += 1

    print(f"\n{'═'*40}")
    print(f"  Results: {passed} passed, {failed} failed")
    print(f"{'═'*40}")
    sys.exit(1 if failed else 0)
