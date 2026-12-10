"""One on-demand Monte Carlo at a time on the host, first come first served, across every session and every app
process (Posit Connect may serve one app from several worker processes).

Why: one on-demand Monte Carlo needs about 2.3 GB at its peak (miletus/mc_job.py) and the host has 4 GB, so two at
once could run it out of memory. A lock held in one process would not stop a second process; this queue uses files
in one directory of the host (MILETUS_QUEUE_DIR, default <temp>/miletus-mc-queue):

- waiting/<ticket>: one file per waiting run, named so that names sort in arrival order; it holds the process id,
  so a ticket of a process that has ended is dropped.
- run.lock: the run lock (fcntl.flock: the system releases it when its process ends, so a crash never blocks
  the queue). Only the first ticket in line may take it.
- running.json: the run in progress (start time, draws done, estimated seconds), for the waiting sessions' estimate.

POSIX only (fcntl), as the hosts the app runs on (Linux).
"""
from __future__ import annotations

import fcntl
import json
import os
import tempfile
import time
import uuid

POLL = 0.5


class Cancelled(Exception):
    pass


def qdir():
    d = os.environ.get('MILETUS_QUEUE_DIR') or os.path.join(tempfile.gettempdir(), 'miletus-mc-queue')
    os.makedirs(os.path.join(d, 'waiting'), exist_ok=True)
    return d


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _tickets():
    """The waiting tickets in arrival order; tickets of processes that have ended are removed."""
    w = os.path.join(qdir(), 'waiting')
    out = []
    for name in sorted(os.listdir(w)):
        try:
            pid = int(name.split('-')[1])
        except (IndexError, ValueError):
            continue
        if _alive(pid):
            out.append(name)
        else:
            try:
                os.remove(os.path.join(w, name))
            except FileNotFoundError:
                pass
    return out


def join():
    """A new ticket at the end of the line."""
    name = f'{time.time_ns():020d}-{os.getpid()}-{uuid.uuid4().hex[:8]}'
    with open(os.path.join(qdir(), 'waiting', name), 'w') as f:
        f.write(str(os.getpid()))
    return name


def leave(ticket):
    try:
        os.remove(os.path.join(qdir(), 'waiting', ticket))
    except FileNotFoundError:
        pass


def position(ticket):
    """0: next in line; k: k runs wait ahead of this one; None: not waiting."""
    t = _tickets()
    return t.index(ticket) if ticket in t else None


def running():
    """The run in progress: dict(started, done, total, estimate_s), or None (no run holds the lock)."""
    d = qdir()
    try:
        with open(os.path.join(d, 'running.json')) as f:
            st = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    with open(os.path.join(d, 'run.lock'), 'a+') as lk:      # the lock is free: the file is left from a crash
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return st
        fcntl.flock(lk, fcntl.LOCK_UN)
    return None


def remaining_seconds(estimate_s):
    """About how long the run in progress still needs (0 if none), from its share of draws done."""
    st = running()
    if st is None:
        return 0.0
    if st.get('total'):
        return max(0.0, st['estimate_s'] * (1 - st['done'] / st['total']))
    return max(0.0, st['estimate_s'] - (time.time() - st['started']))


def wait_seconds(ticket, estimate_s):
    """About how long until the run of this ticket starts: the run in progress, then each run ahead."""
    k = position(ticket)
    return remaining_seconds(estimate_s) + (k or 0) * estimate_s


class Slot:
    """The run lock, taken in line: with Slot(ticket, cancelled, estimate_s) as slot: ... slot.progress(j, n)."""

    def __init__(self, ticket, cancelled, estimate_s):
        self.ticket, self.cancelled, self.estimate_s = ticket, cancelled, estimate_s
        self.lock = None

    def __enter__(self):
        d = qdir()
        try:
            while True:
                if self.cancelled():
                    raise Cancelled
                t = _tickets()
                if t and t[0] == self.ticket:
                    lk = open(os.path.join(d, 'run.lock'), 'a+')
                    try:
                        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        lk.close()
                    else:
                        self.lock = lk
                        leave(self.ticket)
                        self.started = time.time()
                        self._write(0, 0)
                        return self
                elif self.ticket not in t:                 # removed from outside: join again at the end
                    raise Cancelled
                time.sleep(POLL)
        except BaseException:
            leave(self.ticket)
            raise

    def _write(self, done, total):
        p = os.path.join(qdir(), 'running.json')
        tmp = p + f'.{os.getpid()}.tmp'
        with open(tmp, 'w') as f:
            json.dump(dict(started=self.started, done=done, total=total, estimate_s=self.estimate_s), f)
        os.replace(tmp, p)

    def progress(self, done, total):
        self._write(done, total)

    def __exit__(self, *exc):
        try:
            os.remove(os.path.join(qdir(), 'running.json'))
        except FileNotFoundError:
            pass
        fcntl.flock(self.lock, fcntl.LOCK_UN)
        self.lock.close()
        return False
