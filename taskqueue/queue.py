"""In-memory task queue with priority support.

Simulates a message queue (like SQS/RabbitMQ) for demo purposes.
Tasks go through states: pending → processing → completed / failed.
"""

import time
import uuid
import threading
from collections import defaultdict
from queue import PriorityQueue


class Task:
    def __init__(self, task_type: str, payload: dict, priority: int = 5):
        self.id = str(uuid.uuid4())[:8]
        self.task_type = task_type
        self.payload = payload
        self.priority = priority  # 1 = highest, 10 = lowest
        self.status = "pending"
        self.created_at = time.time()
        self.started_at: float | None = None
        self.completed_at: float | None = None
        self.result: str | None = None
        self.worker_id: str | None = None
        self.retries = 0
        self.max_retries = 3

    def to_dict(self) -> dict:
        d = {
            "id": self.id,
            "task_type": self.task_type,
            "payload": self.payload,
            "priority": self.priority,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "result": self.result,
            "worker_id": self.worker_id,
            "retries": self.retries,
        }
        if self.completed_at and self.started_at:
            d["duration_ms"] = round((self.completed_at - self.started_at) * 1000)
        if self.started_at and not self.completed_at:
            d["running_for_ms"] = round((time.time() - self.started_at) * 1000)
        return d

    def __lt__(self, other):
        return self.priority < other.priority


class TaskQueue:
    """Thread-safe priority task queue with task tracking."""

    def __init__(self):
        self._queue: PriorityQueue[Task] = PriorityQueue()
        self._tasks: dict[str, Task] = {}  # all tasks by ID
        self._lock = threading.Lock()
        self._stats = defaultdict(int)

    def submit(self, task_type: str, payload: dict, priority: int = 5) -> Task:
        task = Task(task_type, payload, priority)
        with self._lock:
            self._tasks[task.id] = task
            self._stats["submitted"] += 1
        self._queue.put(task)
        return task

    def poll(self, worker_id: str) -> Task | None:
        """Worker polls for the next task (highest priority first)."""
        try:
            task = self._queue.get_nowait()
        except Exception:
            return None

        with self._lock:
            task.status = "processing"
            task.started_at = time.time()
            task.worker_id = worker_id
            self._stats["processing"] += 1
        return task

    def complete(self, task_id: str, result: str = "done"):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task.status = "completed"
            task.completed_at = time.time()
            task.result = result
            self._stats["processing"] -= 1
            self._stats["completed"] += 1

    def fail(self, task_id: str, error: str = "error"):
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return
            task.retries += 1
            if task.retries < task.max_retries:
                task.status = "pending"
                task.started_at = None
                task.worker_id = None
                self._stats["processing"] -= 1
                self._stats["retries"] += 1
                self._queue.put(task)  # re-enqueue
            else:
                task.status = "failed"
                task.completed_at = time.time()
                task.result = error
                self._stats["processing"] -= 1
                self._stats["failed"] += 1

    def get_task(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    def get_queue_size(self) -> int:
        return self._queue.qsize()

    def get_all_tasks(self, limit: int = 50) -> list[dict]:
        with self._lock:
            tasks = sorted(self._tasks.values(), key=lambda t: t.created_at, reverse=True)
            return [t.to_dict() for t in tasks[:limit]]

    def get_stats(self) -> dict:
        with self._lock:
            return {
                "queue_depth": self._queue.qsize(),
                "total_submitted": self._stats["submitted"],
                "processing": self._stats["processing"],
                "completed": self._stats["completed"],
                "failed": self._stats["failed"],
                "retries": self._stats["retries"],
                "total_tracked": len(self._tasks),
            }

    def clear(self):
        with self._lock:
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except Exception:
                    break
            self._tasks.clear()
            self._stats.clear()
