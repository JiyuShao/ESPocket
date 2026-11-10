"""Session clocks, actual allocated disk accounting and measured process RSS."""
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
from .controls import Budget, CAPS, Refused


class Clock:
    def __init__(self, now=time.monotonic, sleep=time.sleep):
        self.now, self.sleep = now, sleep
        self.start = now()
        self.phase_end = self.start + 60
        self.read_start = self.pass_start = self.rpc_start = None
        self.cleanup_started = False
        self.reading = False

    def begin_reads(self):
        if self.read_start is not None:
            raise Refused('reads replay')
        self.read_start = self.now()
        self.reading = True

    def begin_pass(self):
        self.pass_start = self.now()

    def begin_rpc(self):
        self.rpc_start = self.now()

    def left(self, limit=3):
        now = self.now()
        ends = [self.start + 2100]
        if self.reading:
            if None in (self.read_start, self.pass_start, self.rpc_start):
                raise Refused('missing read clock')
            # Reserve 120 seconds for cleanup within the absolute session bound.
            ends += [self.start + 1980, self.read_start + 1800,
                     self.pass_start + 900, self.rpc_start + 30]
        else:
            ends.append(self.phase_end)
        left = min(ends) - now
        if left <= 0:
            raise Refused('absolute phase/overall deadline')
        return min(limit, left)

    def remaining(self, phase='read'):
        if phase == 'cleanup' and not self.cleanup_started:
            raise Refused('missing cleanup clock')
        return self.left()

    def cleanup(self):
        if self.cleanup_started:
            raise Refused('cleanup replay')
        self.cleanup_started = True
        self.reading = False
        self.phase_end = min(self.start + 2100, self.now() + 120)

    begin_cleanup = cleanup

    def wait(self, seconds):
        if self.left(seconds) < seconds:
            raise Refused('sleep crosses deadline')
        self.sleep(seconds)
        self.left()


class RSS:
    def __init__(self, limit=192*1024*1024, measure=None):
        self.limit = limit
        self.measure = measure or self.actual
        self.peak = 0

    @staticmethod
    def actual():
        # ru_maxrss is bytes on macOS and KiB on Linux; it is a measured high water mark.
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(value if sys.platform == 'darwin' else value * 1024)

    def check(self):
        self.peak = max(self.peak, self.measure())
        if self.peak > self.limit:
            raise Refused('RSS limit exceeded')
        return self.peak


def private_directory(path):
    p = Path(path)
    p.mkdir(mode=0o700)  # exclusive: never reuse an attempt directory
    s = p.lstat()
    if not stat.S_ISDIR(s.st_mode) or stat.S_IMODE(s.st_mode) != 0o700:
        raise Refused('private directory mode')
    return p


def private_file(path):
    p = Path(path)
    parent = p.parent.lstat()
    if not stat.S_ISDIR(parent.st_mode) or stat.S_IMODE(parent.st_mode) != 0o700:
        raise Refused('private parent')
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        return os.fdopen(fd, 'wb', buffering=0)
    except BaseException:
        os.close(fd)
        raise


class DiskGuard:
    def __init__(self, root, rss=None, caps=None, total=251*1024*1024,
                 retained_roots=(), retained_categories=None):
        self.root = Path(root)
        self.categories = {}
        self.retained_roots = tuple(Path(p) for p in retained_roots)
        self.retained_categories = dict(retained_categories or {})
        self.caps = dict(caps or CAPS)
        if any(category not in self.caps for category in self.retained_categories.values()):
            raise Refused('invalid retained category')
        for name in self.retained_categories:
            p = Path(name)
            if not p.is_absolute() or not any(p == r or p.is_relative_to(r) for r in self.retained_roots):
                raise Refused('retained category outside explicit roots')
        self.total = total
        self.rss = rss or RSS()
        self.terminal = False
        self.totals = dict.fromkeys(self.caps, 0)

    def register(self, path, category):
        p = Path(path)
        if category not in self.caps or p.parent != self.root or p.name in self.categories:
            raise Refused('invalid/duplicate evidence registration')
        self.categories[p.name] = category

    def refresh(self):
        totals = dict.fromkeys(self.caps, 0)
        seen, seen_paths = set(), set()
        members = 0
        # Only caller-declared roots are scanned. No historical discovery, DB,
        # deletion, filesystem headroom or managed-resource admission is implied.
        paths = []
        for root in (self.root, *self.retained_roots):
            if root.is_symlink():
                raise Refused('inventory root symlink')
            if root.is_dir():
                for parent, dirs, files in os.walk(root, followlinks=False):
                    paths.append(Path(parent))
                    paths.extend(Path(parent)/name for name in files)
                    for name in dirs:
                        if (Path(parent)/name).is_symlink():
                            raise Refused('inventory directory symlink')
            else:
                paths.append(root)  # missing required roots fail lstat
        for p in paths:
            name = str(p.absolute())
            if name in seen_paths:
                continue
            seen_paths.add(name)
            members += 1
            if members > 8192:
                raise Refused('inventory member bound')
            s = p.lstat()
            if not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)):
                raise Refused('unexpected evidence kind')
            key = (s.st_dev, s.st_ino)
            if key in seen:
                raise Refused('aliased evidence inode')
            seen.add(key)
            category = self.retained_categories.get(name, 'other')
            if p.parent == self.root:
                category = self.categories.get(p.name, category)
            totals[category] += s.st_blocks*512
        missing = set(self.retained_categories)-seen_paths
        if missing:
            raise Refused('registered retained evidence missing')
        self.members = members
        self.totals = totals
        if self.terminal:
            self.rss.peak = max(self.rss.peak, self.rss.measure())
        else:
            self.rss.check()
        if any(totals[k] > self.caps[k] for k in totals) or sum(totals.values()) > self.total:
            raise Refused('allocated budget exceeded')
        return totals

    def before(self, category, pending):
        if category not in self.caps or type(pending) is not int or pending < 0:
            raise Refused('invalid pending write')
        current = self.refresh()
        projected = dict(current)
        projected[category] += pending + 65536
        # Terminal failure/cleanup is admitted from the last reserved MiB.
        if category != 'other':
            projected['other'] += 1024*1024
        if (any(projected[k] > self.caps[k] for k in projected)
                or sum(projected.values()) > self.total):
            raise Refused('allocated budget/terminal reserve')


class Sink:
    def __init__(self, file, guard, category):
        self.file, self.guard, self.category = file, guard, category

    def write(self, data):
        self.guard.before(self.category, len(data))
        n = self.file.write(data)
        self.guard.refresh()  # includes bytes written even if a short write follows
        if n != len(data):
            raise Refused('short evidence write')
        return n

    def event(self, value):
        self.write((json.dumps(value, separators=(',', ':'))+'\n').encode())


class Capture:
    def __init__(self, rx, tx, events):
        self.rx, self.tx, self.events = rx, tx, events

    def raw(self, category, data):
        (self.rx if category == 'rx' else self.tx).write(data)

    def event(self, value):
        self.events.event(value)
