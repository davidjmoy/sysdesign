from flask import Blueprint, request, jsonify

from taskqueue.queue import TaskQueue
from taskqueue.worker import WorkerPool

taskqueue_bp = Blueprint("taskqueue", __name__)

# Shared instances
queue = TaskQueue()
pool = WorkerPool(queue)

VALID_TASK_TYPES = ["email", "image_resize", "report", "notification", "data_export", "webhook"]


# ---------- Submit task ----------
@taskqueue_bp.route("/api/tasks", methods=["POST"])
def submit_task():
    """Submit a task to the queue
    ---
    tags:
      - Task Queue
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - task_type
          properties:
            task_type:
              type: string
              enum: [email, image_resize, report, notification, data_export, webhook]
              example: "email"
            payload:
              type: object
              example: {"to": "user@example.com"}
            priority:
              type: integer
              minimum: 1
              maximum: 10
              example: 5
              description: "1 = highest, 10 = lowest"
    responses:
      201:
        description: Task submitted
      400:
        description: Invalid input
    """
    data = request.get_json(silent=True) or {}
    task_type = data.get("task_type", "email")
    if task_type not in VALID_TASK_TYPES:
        return jsonify({"error": f"Invalid task_type. Choose from: {VALID_TASK_TYPES}"}), 400

    payload = data.get("payload", {})
    priority = max(1, min(10, data.get("priority", 5)))

    task = queue.submit(task_type, payload, priority)
    return jsonify(task.to_dict()), 201


# ---------- Batch submit ----------
@taskqueue_bp.route("/api/tasks/batch", methods=["POST"])
def batch_submit():
    """Submit multiple random tasks
    ---
    tags:
      - Task Queue
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            count:
              type: integer
              example: 10
    responses:
      201:
        description: Tasks submitted
    """
    import random
    data = request.get_json(silent=True) or {}
    count = max(1, min(100, data.get("count", 10)))

    tasks = []
    for _ in range(count):
        t = queue.submit(
            task_type=random.choice(VALID_TASK_TYPES),
            payload={"auto": True},
            priority=random.randint(1, 10),
        )
        tasks.append(t.to_dict())

    return jsonify({"submitted": len(tasks), "tasks": tasks}), 201


# ---------- Get task ----------
@taskqueue_bp.route("/api/tasks/<task_id>")
def get_task(task_id):
    """Get a task by ID
    ---
    tags:
      - Task Queue
    parameters:
      - in: path
        name: task_id
        type: string
        required: true
    responses:
      200:
        description: Task details
      404:
        description: Task not found
    """
    task = queue.get_task(task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task.to_dict())


# ---------- List tasks ----------
@taskqueue_bp.route("/api/tasks")
def list_tasks():
    """List recent tasks
    ---
    tags:
      - Task Queue
    responses:
      200:
        description: List of tasks
    """
    return jsonify(queue.get_all_tasks(limit=50))


# ---------- Queue stats ----------
@taskqueue_bp.route("/api/stats")
def stats():
    """Get queue and worker stats
    ---
    tags:
      - Task Queue
    responses:
      200:
        description: Stats
    """
    return jsonify({
        "queue": queue.get_stats(),
        "workers": pool.summary(),
        "worker_list": pool.get_workers(),
    })


# ---------- Add worker ----------
@taskqueue_bp.route("/api/workers", methods=["POST"])
def add_worker():
    """Add a worker node
    ---
    tags:
      - Task Queue
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            speed:
              type: number
              example: 1.0
              description: "Processing speed multiplier (0.5=slow, 1=normal, 2=fast)"
    responses:
      201:
        description: Worker added
    """
    data = request.get_json(silent=True) or {}
    speed = max(0.1, min(5.0, data.get("speed", 1.0)))
    w = pool.add_worker(speed)
    return jsonify(w.to_dict()), 201


# ---------- Remove worker ----------
@taskqueue_bp.route("/api/workers/<worker_id>", methods=["DELETE"])
def remove_worker(worker_id):
    """Remove a worker
    ---
    tags:
      - Task Queue
    parameters:
      - in: path
        name: worker_id
        type: string
        required: true
    responses:
      200:
        description: Worker removed
      404:
        description: Worker not found
    """
    if pool.remove_worker(worker_id):
        return jsonify({"removed": worker_id})
    return jsonify({"error": "Worker not found"}), 404


# ---------- Reset ----------
@taskqueue_bp.route("/api/reset", methods=["POST"])
def reset():
    """Reset queue and workers
    ---
    tags:
      - Task Queue
    responses:
      200:
        description: Reset complete
    """
    pool.remove_all()
    queue.clear()
    return jsonify({"status": "reset"})
