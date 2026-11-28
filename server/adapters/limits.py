"""Be gentle with public portals: at most `rate` requests a second each, and reuse an answer for a day."""
import threading
import time


class RateLimiter:
    def __init__(self, rate_per_s: float):
        self.gap = 1.0 / rate_per_s
        self.next = {}
        self.lock = threading.Lock()

    def wait(self, portal: str):
        with self.lock:
            now = time.monotonic()
            at = max(now, self.next.get(portal, 0.0))
            self.next[portal] = at + self.gap
        if at > now:
            time.sleep(at - now)


class TTLCache:
    # ponytail: in-process dict, lost on restart; move to the database if restarts get frequent
    def __init__(self, seconds: int = 86400, clock=time.time):
        self.seconds, self.clock, self.d = seconds, clock, {}

    def get(self, key):
        hit = self.d.get(key)
        if hit and self.clock() - hit[0] < self.seconds:
            return hit[1]
        return None

    def put(self, key, value):
        self.d[key] = (self.clock(), value)
