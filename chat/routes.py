from flask import Blueprint, request, jsonify
from chat.store import ChatStore

chat_bp = Blueprint("chat", __name__)
store = ChatStore()


# ---------- Rooms ----------
@chat_bp.route("/api/rooms")
def list_rooms():
    """List all chat rooms
    ---
    tags:
      - Chat
    responses:
      200:
        description: List of rooms
    """
    return jsonify(store.list_rooms())


@chat_bp.route("/api/rooms", methods=["POST"])
def create_room():
    """Create a chat room
    ---
    tags:
      - Chat
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name]
          properties:
            name:
              type: string
              example: "Design Review"
    responses:
      201:
        description: Room created
    """
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "name is required"}), 400
    room = store.create_room(name)
    return jsonify(room.to_dict()), 201


@chat_bp.route("/api/rooms/<room_id>")
def get_room(room_id):
    """Get room details with recent messages
    ---
    tags:
      - Chat
    parameters:
      - in: path
        name: room_id
        type: string
        required: true
    responses:
      200:
        description: Room details
      404:
        description: Room not found
    """
    room = store.get_room(room_id)
    if not room:
        return jsonify({"error": "Room not found"}), 404
    return jsonify(room.to_dict(include_messages=True))


# ---------- Messages ----------
@chat_bp.route("/api/rooms/<room_id>/messages", methods=["POST"])
def send_message(room_id):
    """Send a message to a room
    ---
    tags:
      - Chat
    parameters:
      - in: path
        name: room_id
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [user, text]
          properties:
            user:
              type: string
              example: "alice"
            text:
              type: string
              example: "Hello everyone!"
    responses:
      201:
        description: Message sent
      400:
        description: Invalid input
      404:
        description: Room not found
    """
    data = request.get_json(silent=True) or {}
    user = data.get("user", "").strip()
    text = data.get("text", "").strip()
    if not user or not text:
        return jsonify({"error": "user and text are required"}), 400
    if len(text) > 1000:
        return jsonify({"error": "Message too long (max 1000 chars)"}), 400

    msg = store.send_message(room_id, user, text)
    if not msg:
        return jsonify({"error": "Room not found"}), 404
    return jsonify(msg.to_dict()), 201


@chat_bp.route("/api/rooms/<room_id>/messages")
def get_messages(room_id):
    """Poll for new messages (long-polling style)
    ---
    tags:
      - Chat
    parameters:
      - in: path
        name: room_id
        type: string
        required: true
      - in: query
        name: since
        type: number
        required: false
        description: "Timestamp — only return messages after this time"
    responses:
      200:
        description: List of messages
    """
    since = request.args.get("since", 0, type=float)
    msgs = store.get_messages(room_id, since=since)
    return jsonify(msgs)


# ---------- Presence ----------
@chat_bp.route("/api/rooms/<room_id>/join", methods=["POST"])
def join_room(room_id):
    """Join a chat room
    ---
    tags:
      - Chat
    parameters:
      - in: path
        name: room_id
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [user]
          properties:
            user:
              type: string
              example: "alice"
    responses:
      200:
        description: Joined
      404:
        description: Room not found
    """
    data = request.get_json(silent=True) or {}
    user = data.get("user", "").strip()
    if not user:
        return jsonify({"error": "user is required"}), 400
    if store.join_room(room_id, user):
        return jsonify({"joined": room_id, "user": user})
    return jsonify({"error": "Room not found"}), 404


@chat_bp.route("/api/heartbeat", methods=["POST"])
def heartbeat():
    """Send presence heartbeat
    ---
    tags:
      - Chat
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [user]
          properties:
            user:
              type: string
              example: "alice"
    responses:
      200:
        description: OK
    """
    data = request.get_json(silent=True) or {}
    user = data.get("user", "").strip()
    if user:
        store.heartbeat(user)
    return jsonify({"status": "ok"})


@chat_bp.route("/api/online")
def online_users():
    """Get online users
    ---
    tags:
      - Chat
    responses:
      200:
        description: List of online users
    """
    return jsonify(store.get_online_users())


# ---------- Stats ----------
@chat_bp.route("/api/stats")
def stats():
    """Get chat stats
    ---
    tags:
      - Chat
    responses:
      200:
        description: Chat statistics
    """
    return jsonify(store.get_stats())


# ---------- Reset ----------
@chat_bp.route("/api/reset", methods=["POST"])
def reset():
    """Reset all chat data
    ---
    tags:
      - Chat
    responses:
      200:
        description: Reset complete
    """
    store.clear()
    return jsonify({"status": "reset"})
