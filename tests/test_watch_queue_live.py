"""A review run is mostly deterministic, so it has no agent process to spot.

The grid and the Activity pane used to rely on an agent command line carrying
Company:/Role:, which prepare_role.py and finalise_docs.py never have. While a
run for this repo is active, a task whose log is being written is running.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import watch_queue as W


def _setup(tmp_path, monkeypatch):
    logs = tmp_path / "logs"
    logs.mkdir()
    monkeypatch.setattr(W, "LOGS", str(logs))
    q = tmp_path / "queue.tsv"
    q.write_text("Acme\tEngineer\thttps://x\ty.docx\tATS\tacme-engineer\n")
    monkeypatch.setattr(W, "active_paths", lambda arg: (str(q), str(tmp_path / "queue.done")))
    monkeypatch.setattr(W, "runner_active", lambda: True)
    log = logs / "Acme-Engineer.log"
    log.write_text("working\n")
    return log


def test_a_fresh_task_log_counts_as_running(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    assert "Acme|Engineer" in W.live_tasks()


def test_a_quiet_task_log_does_not(tmp_path, monkeypatch):
    log = _setup(tmp_path, monkeypatch)
    old = time.time() - 600
    os.utime(log, (old, old))
    assert "Acme|Engineer" not in W.live_tasks()


def test_no_fallback_without_an_active_run(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setattr(W, "runner_active", lambda: False)
    assert "Acme|Engineer" not in W.live_tasks()
