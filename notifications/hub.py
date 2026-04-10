"""Real-time notification system using Server-Sent Events (SSE).

Supports multiple channels, notification types, fan-out to subscribers,
and priority levels. Uses SSE for real push delivery.
"""

import time
import uuid
import queue
import threading
from collections import defaultdict


class Notification:
    def __init__(self, channel: str, ntype: str, title: str, body: str,
                 priority: str = "normal", sender: str = "system"):
        self.id = str(uuid.uuid4())[:8]
        self.channel = channel
        self.ntype = ntype  # info, success, warning, error, alert
        self.title = title
        self.body = body
        self.priority = priority  # low, normal, high, critical
        self.sender = sender
        self.timestamp = time.time()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "channel": self.channel,
            "type": self.ntype,
            "title": self.title,
            "body": self.body,
            "priority": self.priority,
            "sender": self.sender,
            "timestamp": self.timestamp,
        }


class NotificationHub:
    """Central hub for publishing and subscribing to notifications via SSE."""

    def __init__(self):
        self._subscribers: dict[str, list[queue.Queue]] = defaultdict(list)
        self._history: list[Notification] = []
        self._channel_stats: dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()
        self._total_sent = 0
        self._total_subscribers = 0

    def subscribe(self, channel: str) -> queue.Queue:
        """Subscribe to a channel. Returns a Queue that receives notifications."""
        q = queue.Queue(maxsize=1000)
        with self._lock:
            self._subscribers[channel].append(q)
            self._total_subscribers += 1
        return q

    def unsubscribe(self, channel: str, q: queue.Queue):
        with self._lock:
            if channel in self._subscribers:
                try:
                    self._subscribers[channel].remove(q)
                except ValueError:
                    pass

    def publish(self, channel: str, ntype: str, title: str, body: str,
                priority: str = "normal", sender: str = "system") -> Notification:
        """Publish a notification to a channel — fans out to all subscribers."""
        notif = Notification(channel, ntype, title, body, priority, sender)

        with self._lock:
            self._history.append(notif)
            if len(self._history) > 500:
                self._history = self._history[-500:]
            self._channel_stats[channel] += 1
            self._total_sent += 1

            # Fan-out to all subscribers of this channel
            for q in self._subscribers.get(channel, []):
                try:
                    q.put_nowait(notif)
                except queue.Full:
                    pass  # drop message, don't kill subscriber

            # Also fan-out to "all" channel subscribers
            if channel != "all":
                for q in self._subscribers.get("all", []):
                    try:
                        q.put_nowait(notif)
                    except queue.Full:
                        pass  # drop message, don't kill subscriber

        return notif

    def get_history(self, channel: str | None = None, limit: int = 50) -> list[dict]:
        with self._lock:
            if channel:
                msgs = [n for n in self._history if n.channel == channel]
            else:
                msgs = self._history
            return [n.to_dict() for n in msgs[-limit:]]

    def get_channels(self) -> list[dict]:
        with self._lock:
            channels = set(self._channel_stats.keys())
            channels.update(self._subscribers.keys())
            return [
                {
                    "name": ch,
                    "subscribers": len(self._subscribers.get(ch, [])),
                    "messages_sent": self._channel_stats.get(ch, 0),
                }
                for ch in sorted(channels)
            ]

    def get_stats(self) -> dict:
        with self._lock:
            return {
                "total_sent": self._total_sent,
                "total_subscribers": sum(len(q) for q in self._subscribers.values()),
                "channels": len(set(self._channel_stats.keys())),
                "history_size": len(self._history),
            }

    def clear(self):
        with self._lock:
            self._history.clear()
            self._channel_stats.clear()
            self._total_sent = 0
