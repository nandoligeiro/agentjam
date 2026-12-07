"""Bounded retry policy; only trusted pre-dispatch failure attestations qualify."""
from dataclasses import dataclass
import random

@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 1

    def __post_init__(self):
        if type(self.max_attempts) is not int or not 1<=self.max_attempts<=5:
            raise ValueError("Retry max attempts must be between 1 and 5")

    def delay(self, attempt: int) -> float | None:
        if attempt>=self.max_attempts:
            return None
        # Equal jitter: avoid zero delay and synchronize fewer workers.
        cap=min(300,10*2**(attempt-1))
        return random.uniform(cap/2,cap)
