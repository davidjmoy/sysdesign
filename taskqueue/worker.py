"""Worker pool that processes tasks from the queue.

Workers run in background threads, simulating real async processing.
Each task takes a random amount of time (simulating real work).
"""

import time
import random
import threading

from taskqueue.queue import TaskQueue


class Worker:
    def __init__(self, worker_id: str, task_queue: TaskQueue, speed: float = 1.0):
        self.id = worker_id
        self.queue = task_queue
        self.speed = speed  # multiplier (1.0 = normal, 0.5 = slow, 2.0 = fast)
        self.running = False
        self.tasks_processed = 0
        self._thread: threading.Thread | None = None

    def start(self):
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False

    def _run(self):
        while self.running:
            task = self.queue.poll(self.id)
            if task is None:
                time.sleep(0.1)  # no work, wait a bit
                continue

            # Simulate processing time based on task type
            durations = {
                "email": (0.5, 1.5),
                "image_resize": (1.0, 3.0),
                "report": (2.0, 5.0),
                "notification": (0.2, 0.8),
                "data_export": (1.5, 4.0),
                "webhook": (0.3, 1.0),
            }
            lo, hi = durations.get(task.task_type, (0.5, 2.0))
            work_time = random.uniform(lo, hi) / self.speed

            time.sleep(work_time)

            # 10% chance of failure for realism
            if random.random() < 0.1:
                self.queue.fail(task.id, f"Simulated failure on {self.id}")
            else:
                self.queue.complete(task.id, f"Processed by {self.id}")
                self.tasks_processed += 1

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "running": self.running,
            "speed": self.speed,
            "tasks_processed": self.tasks_processed,
        }


class WorkerPool:
    def __init__(self, task_queue: TaskQueue):
        self.queue = task_queue
        self.workers: dict[str, Worker] = {}
        self._counter = 0

    def add_worker(self, speed: float = 1.0) -> Worker:
        self._counter += 1
        wid = f"worker-{self._counter}"
        w = Worker(wid, self.queue, speed)
        self.workers[wid] = w
        w.start()
        return w

    def remove_worker(self, worker_id: str) -> bool:
        w = self.workers.pop(worker_id, None)
        if w:
            w.stop()
            return True
        return False

    def remove_all(self):
        for w in self.workers.values():
            w.stop()
        self.workers.clear()
        self._counter = 0

    def get_workers(self) -> list[dict]:
        return [w.to_dict() for w in self.workers.values()]

    def summary(self) -> dict:
        active = sum(1 for w in self.workers.values() if w.running)
        total_processed = sum(w.tasks_processed for w in self.workers.values())
        return {
            "total_workers": len(self.workers),
            "active_workers": active,
            "total_processed": total_processed,
        }
