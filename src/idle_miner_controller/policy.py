from __future__ import annotations


class ServerPolicy:
    def __init__(self, resume_below: float, pause_above: float, resume_after: float) -> None:
        self.resume_below = resume_below
        self.pause_above = pause_above
        self.resume_after = resume_after
        self.mining = False
        self._idle_since: float | None = None

    def reset(self) -> None:
        self.mining = False
        self._idle_since = None

    def update(self, cpu_percent: float | None, safe_signal: bool | None, now: float) -> bool:
        if cpu_percent is None or (safe_signal is not None and not safe_signal):
            self._idle_since = None
            self.mining = False
            return self.mining

        if self.mining:
            if cpu_percent >= self.pause_above:
                self.mining = False
                self._idle_since = None
            return self.mining

        if cpu_percent <= self.resume_below:
            if self._idle_since is None:
                self._idle_since = now
            elif now - self._idle_since >= self.resume_after:
                self.mining = True
        else:
            self._idle_since = None
        return self.mining
