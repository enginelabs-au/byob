"""Estimate only while the launcher is receiving new runtime bytes."""
import math


class Transfer:
    def __init__(self, total, started):
        self.total = total
        self.started = self.sampled = self.advanced = started
        self.baseline = self.previous = 0

    def estimate(self, size, now):
        if not size or not self.previous or size < self.previous:
            self.sampled, self.baseline = now, size
        if size > self.previous:
            self.advanced = now
        self.previous = size
        span = now - self.sampled
        if not self.baseline < size < self.total or span < .75 or now - self.advanced >= 2:
            return ''
        # Allow a second for verification and unpacking. Never count down through a stall.
        left = (self.total - size) * span / (size - self.baseline) + 1
        if now - self.started + left <= 5:
            return ''
        return f'About {math.ceil(left / 60)} min left' if left >= 60 else f'About {math.ceil(left)} s left'
