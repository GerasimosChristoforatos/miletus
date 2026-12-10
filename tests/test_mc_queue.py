"""The on-demand Monte Carlo queue (miletus/mc_queue.py): one run at a time on the host, in arrival order; a run
cancelled while it waits leaves the line; a ticket of a process that has ended is dropped."""
import os
import subprocess
import sys
import threading
import time

import pytest

from miletus import mc_queue as Q


@pytest.fixture(autouse=True)
def queue_dir(tmp_path, monkeypatch):
    monkeypatch.setenv('MILETUS_QUEUE_DIR', str(tmp_path))
    monkeypatch.setattr(Q, 'POLL', 0.05)


def test_one_at_a_time_in_arrival_order_and_cancel_while_waiting():
    order, inside, peak = [], [0], [0]
    gate = threading.Event()
    cancel_c = threading.Event()
    errors = []

    def job(name, ticket, hold, cancelled=lambda: False):
        try:
            with Q.Slot(ticket, cancelled, 60):
                inside[0] += 1
                peak[0] = max(peak[0], inside[0])
                order.append(name)
                if name == 'A':
                    gate.wait(5)
                time.sleep(hold)
                inside[0] -= 1
        except Q.Cancelled:
            order.append(name + ' cancelled')
        except Exception as e:      # noqa: BLE001
            errors.append(e)

    ta, tb, tc = Q.join(), Q.join(), Q.join()
    ths = [threading.Thread(target=job, args=('A', ta, 0.1)),
           threading.Thread(target=job, args=('B', tb, 0.1)),
           threading.Thread(target=job, args=('C', tc, 0.1, cancel_c.is_set))]
    for t in ths:
        t.start()
    time.sleep(0.4)
    assert Q.running() is not None
    assert Q.position(tb) == 0 and Q.position(tc) == 1       # B next, C behind it
    assert Q.wait_seconds(tc, 60) >= 60                      # the run in progress, then B
    cancel_c.set()
    time.sleep(0.3)
    assert Q.position(tc) is None                            # C left the line
    gate.set()
    for t in ths:
        t.join(10)
    assert not errors
    assert order == ['A', 'C cancelled', 'B'] and peak[0] == 1
    assert Q.running() is None


def test_a_ticket_of_an_ended_process_is_dropped():
    p = subprocess.run([sys.executable, '-c', 'import os; print(os.getpid())'], capture_output=True, text=True)
    dead = int(p.stdout)
    name = f'{0:020d}-{dead}-deadbeef'
    with open(os.path.join(Q.qdir(), 'waiting', name), 'w') as f:
        f.write(str(dead))
    t = Q.join()
    assert Q.position(t) == 0                                # the dead ticket ahead of it is gone
    with Q.Slot(t, lambda: False, 60):
        assert Q.running() is not None


def test_another_process_holding_the_run_blocks_this_one():
    code = ('import time; from miletus import mc_queue as Q\n'
            't = Q.join()\n'
            'with Q.Slot(t, lambda: False, 60):\n'
            '    print("in", flush=True); time.sleep(1.5)\n')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, text=True,
                         env={**os.environ, 'PYTHONPATH': root})
    assert p.stdout.readline().strip() == 'in'
    t0 = time.time()
    with Q.Slot(Q.join(), lambda: False, 60):
        waited = time.time() - t0
    p.wait(10)
    assert waited > 0.8                                      # it waited for the other process's run to end
