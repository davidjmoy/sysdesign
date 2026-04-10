"""In-memory chat system: rooms, messages, presence tracking."""

import time
import uuid
import threading
from collections import defaultdict


class Message:
    def __init__(self, room_id: str, user: str, text: str):
        self.id = str(uuid.uuid4())[:8]
        self.room_id = room_id
        self.user = user
        self.text = text
        self.timestamp = time.time()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "room_id": self.room_id,
            "user": self.user,
            "text": self.text,
            "timestamp": self.timestamp,
        }


class Room:
    def __init__(self, room_id: str, name: str):
        self.id = room_id
        self.name = name
        self.messages: list[Message] = []
        self.members: set[str] = set()
        self.created_at = time.time()

    def add_message(self, user: str, text: str) -> Message:
        msg = Message(self.id, user, text)
        self.messages.append(msg)
        # Keep last 200 messages per room
        if len(self.messages) > 200:
            self.messages = self.messages[-200:]
        return msg

    def to_dict(self, include_messages: bool = False) -> dict:
        d = {
            "id": self.id,
            "name": self.name,
            "members": sorted(self.members),
            "member_count": len(self.members),
            "message_count": len(self.messages),
            "created_at": self.created_at,
        }
        if include_messages:
            d["messages"] = [m.to_dict() for m in self.messages[-50:]]
        return d


class ChatStore:
    """Thread-safe in-memory chat store."""

    def __init__(self):
        self._rooms: dict[str, Room] = {}
        self._online_users: dict[str, float] = {}  # user → last_seen
        self._lock = threading.Lock()
        self._message_counter = 0
        # Seed default rooms
        self._create_room("general", "General")
        self._create_room("random", "Random")
        self._create_room("tech", "Tech")

    def _create_room(self, room_id: str, name: str) -> Room:
        room = Room(room_id, name)
        self._rooms[room_id] = room
        return room

    # --- Rooms ---
    def create_room(self, name: str) -> Room:
        with self._lock:
            room_id = name.lower().replace(" ", "-")[:20]
            if room_id in self._rooms:
                return self._rooms[room_id]
            return self._create_room(room_id, name)

    def get_room(self, room_id: str) -> Room | None:
        return self._rooms.get(room_id)

    def list_rooms(self) -> list[dict]:
        with self._lock:
            return [r.to_dict() for r in self._rooms.values()]

    # --- Messages ---
    def send_message(self, room_id: str, user: str, text: str) -> Message | None:
        with self._lock:
            room = self._rooms.get(room_id)
            if not room:
                return None
            room.members.add(user)
            self._online_users[user] = time.time()
            self._message_counter += 1
            return room.add_message(user, text)

    def get_messages(self, room_id: str, since: float = 0, limit: int = 50) -> list[dict]:
        room = self._rooms.get(room_id)
        if not room:
            return []
        msgs = [m for m in room.messages if m.timestamp > since]
        return [m.to_dict() for m in msgs[-limit:]]

    # --- Presence ---
    def heartbeat(self, user: str):
        with self._lock:
            self._online_users[user] = time.time()

    def join_room(self, room_id: str, user: str) -> bool:
        with self._lock:
            room = self._rooms.get(room_id)
            if not room:
                return False
            room.members.add(user)
            self._online_users[user] = time.time()
            return True

    def leave_room(self, room_id: str, user: str):
        with self._lock:
            room = self._rooms.get(room_id)
            if room:
                room.members.discard(user)

    def get_online_users(self, timeout: float = 30.0) -> list[str]:
        now = time.time()
        with self._lock:
            return sorted(
                u for u, t in self._online_users.items()
                if now - t < timeout
            )

    # --- Stats ---
    def get_stats(self) -> dict:
        with self._lock:
            total_msgs = sum(len(r.messages) for r in self._rooms.values())
            return {
                "rooms": len(self._rooms),
                "total_messages": total_msgs,
                "messages_sent": self._message_counter,
                "online_users": len(self.get_online_users()),
                "total_users": len(self._online_users),
            }

    def clear(self):
        with self._lock:
            self._rooms.clear()
            self._online_users.clear()
            self._message_counter = 0
            self._create_room("general", "General")
            self._create_room("random", "Random")
            self._create_room("tech", "Tech")
