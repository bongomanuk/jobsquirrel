"""The editor-issued draft approval.

The draft editor already shows the whole email, so asking again in a second
dialog that looked identical read as a bug. The editor now mints a short-lived,
path-specific approval that one send consumes. These cases pin the safety:
one use, right draft, and it expires.
"""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import dashboard as D


@pytest.fixture()
def draft(tmp_path, monkeypatch):
    monkeypatch.setenv("DRAFTS_DIR", str(tmp_path))
    path = tmp_path / "draft.txt"
    path.write_text("To: a@example.com\nSubject: hi\n---\nbody\n")
    D._DRAFT_OK.clear()
    return str(path)


def test_approval_is_consumed_once(draft):
    assert D.approve_draft(draft)["ok"]
    assert D.consume_draft_approval(draft) is True
    assert D.consume_draft_approval(draft) is False


def test_approval_is_tied_to_one_draft(draft, tmp_path):
    other = tmp_path / "other.txt"
    other.write_text("To: b@example.com\n---\nbody\n")
    assert D.approve_draft(draft)["ok"]
    assert D.consume_draft_approval(str(other)) is False
    assert D.consume_draft_approval(draft) is True


def test_an_expired_approval_does_not_send(draft):
    assert D.approve_draft(draft)["ok"]
    key = os.path.realpath(draft)
    D._DRAFT_OK[key] = time.time() - 1          # pretend the window passed
    assert D.consume_draft_approval(draft) is False


def test_a_missing_draft_is_refused(tmp_path):
    assert "error" in D.approve_draft(str(tmp_path / "nope.txt"))
    assert D.approve_draft("")["error"]


def test_a_path_outside_the_drafts_directory_is_refused(tmp_path, monkeypatch):
    outside = tmp_path / "outside.txt"
    outside.write_text("To: a@example.com\nSubject: hi\n---\nbody\n")
    monkeypatch.setenv("DRAFTS_DIR", str(tmp_path / "drafts"))
    assert "error" in D.approve_draft(str(outside))


def test_a_path_inside_the_drafts_directory_is_accepted(tmp_path, monkeypatch):
    inside = tmp_path / "drafts"
    inside.mkdir()
    path = inside / "d.txt"
    path.write_text("To: a@example.com\nSubject: hi\n---\nbody\n")
    monkeypatch.setenv("DRAFTS_DIR", str(inside))
    assert D.approve_draft(str(path))["ok"]
