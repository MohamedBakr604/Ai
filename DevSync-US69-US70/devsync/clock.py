"""Injectable clock so time-dependent rules (undo window, rate limit,
retention) can be tested without sleeping."""
import time


class Clock:
    def __init__(self):
        self.offset = 0.0

    def now(self):
        return time.time() + self.offset

    def advance(self, seconds):
        self.offset += seconds

    def reset(self):
        self.offset = 0.0


clock = Clock()
