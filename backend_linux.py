"""Find and access the game under Proton, through /proc."""
import glob
import os

from common import Stop


class Game:
    def __init__(self, pid, maps):
        self.pid, self.maps, self.fd = pid, maps, None

    def modules(self):
        return "\n".join(self.maps).lower()

    def base(self):
        starts = [int(l.split("-")[0], 16) for l in self.maps
                  if l.lower().endswith("/eldenring.exe")]
        return min(starts) if starts else None

    def open(self, writable):
        self.fd = os.open(f"/proc/{self.pid}/mem", os.O_RDWR if writable else os.O_RDONLY)

    def readable(self, start, end):
        for line in self.maps:
            span, perms = line.split()[:2]
            lo, hi = (int(x, 16) for x in span.split("-"))
            lo, hi = max(lo, start), min(hi, end)
            if lo < hi and "r" in perms:
                yield lo, hi

    def pread(self, addr, size):
        try:
            return os.pread(self.fd, size, addr)
        except OSError:
            return b""

    def pwrite(self, addr, data):
        return os.pwrite(self.fd, data, addr)


def find_game():
    for d in glob.glob("/proc/[0-9]*"):
        try:
            with open(d + "/comm") as f:
                if f.read().strip() != "eldenring.exe":
                    continue
            with open(d + "/maps") as f:
                maps = f.read().splitlines()
        except OSError:
            continue
        return Game(int(d[6:]), maps)
    raise Stop("Elden Ring is not running. Nothing changed.")
