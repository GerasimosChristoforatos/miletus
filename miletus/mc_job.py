"""The on-demand full Monte Carlo of one run, in a worker process of its own (multiprocessing, spawn).

Why a separate process: the Monte Carlo setup (mc.setup, the paper's carbon-factor bootstrap) needs about 2.3 GB at
its peak and keeps about 1.3 GB, while a normal run needs about 250 MB. In a worker, the memory goes back to the
system when the job ends, and if a host has too little memory only the worker is stopped: the app and every other
session go on. The worker runs exactly mc.band, the same code as in the app process, so the numbers are the same.
"""
from __future__ import annotations

import multiprocessing as mp
import queue as queue_mod
import time

CTX = mp.get_context('spawn')


class Cancelled(Exception):
    pass


class WorkerFailed(Exception):
    pass


def _work(settings, done, total, cancel, out):
    try:
        from miletus import mc as MC
        from miletus.config import RunConfig
        cfg = RunConfig(**settings)

        def prog(j, n):
            done.value, total.value = j, n
        try:
            summary, annual, secs, windows = MC.band(cfg, progress=prog, cancel=cancel.is_set, with_windows=True)
        except RuntimeError as e:
            if cancel.is_set() and 'cancelled' in str(e):
                out.put(('cancelled', None))
                return
            raise
        out.put(('ok', dict(key=MC.draws_key(cfg), summary=summary, annual=annual, windows=windows, seconds=secs)))
    except Exception as e:                               # reported to the app, which shows a plain message
        out.put(('error', f'{type(e).__name__}: {e}'))


def run(settings, progress=None, cancelled=None, poll=0.5):
    """mc.band(RunConfig(**settings), with_windows=True) in a worker process, as the dict the app keeps (key, summary,
    annual, windows, seconds). progress(j, n) as mc.band calls it; cancelled() -> True stops the worker (Cancelled).
    A worker that ends without a result (stopped by the system, e.g. out of memory) raises WorkerFailed."""
    done, total = CTX.Value('i', 0), CTX.Value('i', 0)
    cancel, out = CTX.Event(), CTX.Queue()
    p = CTX.Process(target=_work, args=(settings, done, total, cancel, out), daemon=True)
    p.start()
    try:
        while True:
            try:
                status, value = out.get(timeout=poll)    # read before join: a large result must not block the pipe
                break
            except queue_mod.Empty:
                pass
            if progress is not None and total.value:
                progress(done.value, total.value)
            if cancelled is not None and cancelled() and not cancel.is_set():
                cancel.set()
                deadline = time.monotonic() + 10          # the worker stops at its next 50 draws; else it is ended
                while p.is_alive() and time.monotonic() < deadline:
                    p.join(0.2)
                if p.is_alive():
                    p.terminate()
                raise Cancelled
            if not p.is_alive():
                try:
                    status, value = out.get(timeout=1)
                    break
                except queue_mod.Empty:
                    raise WorkerFailed(f'the worker ended without a result (exit code {p.exitcode})') from None
    finally:
        if p.is_alive() and cancel.is_set():
            p.terminate()
        p.join(5)
    if status == 'cancelled':
        raise Cancelled
    if status == 'error':
        raise WorkerFailed(value)
    return value
