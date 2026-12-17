"""Bounded per-process storage for derived chat facts. Never store user prompts."""
from collections import OrderedDict
from hashlib import sha256
from threading import Lock
from time import monotonic
import json


def dataset_key(user_id, rows):
    digest = sha256(str(user_id).encode() + b"\0")
    for row in rows:
        digest.update(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode())
    return digest.hexdigest()


class ContextCache:
    def __init__(self, limit=64, ttl=180, max_bytes=8 * 1024 * 1024, clock=monotonic):
        self.limit, self.ttl, self.max_bytes = limit, ttl, max_bytes
        self.clock = clock
        self.entries = OrderedDict()
        self.size = 0
        self.lock = Lock()

    def get_or_compute(self, key, compute):
        with self.lock:
            now = self.clock()
            for old in list(self.entries):
                if self.entries[old][0] <= now:
                    self.size -= len(self.entries.pop(old)[1])
            hit = self.entries.get(key)
            if hit:
                self.entries.move_to_end(key)
        if hit:
            return json.loads(hit[1])
        result = compute()
        data = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
        if len(data) <= self.max_bytes:
            with self.lock:
                if key in self.entries:
                    self.size -= len(self.entries.pop(key)[1])
                self.entries[key] = self.clock() + self.ttl, data
                self.size += len(data)
                while len(self.entries) > self.limit or self.size > self.max_bytes:
                    self.size -= len(self.entries.popitem(last=False)[1][1])
        return result


cache = ContextCache()
