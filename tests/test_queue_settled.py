"""Settled roles leave the queue, and a truncated advert key still resolves.

Two drifts motivated these checks. A queue row stayed active after its
application was recorded, so the next run picked it up again. And a saved advert
could sit under a 40-character key while the register used the full 80, so the
audit reported a live role with no advert.
"""
import csv
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import register as R

SUB_FIELDS = ["date", "company", "role", "ats", "apply_url", "status", "confidence",
              "cv_file", "cv_sha256", "letter_file", "letter_sha256", "evidence",
              "snapshot_dir", "recorded_at"]


@pytest.fixture()
def reg(tmp_path, monkeypatch):
    path = lambda n: str(tmp_path / n)  # noqa: E731
    monkeypatch.setattr(R, "CSV_PATH", path("apps.csv"))
    monkeypatch.setattr(R, "MD_PATH", path("register.md"))
    monkeypatch.setattr(R, "LOCK_PATH", path("apps.csv.lock"))
    monkeypatch.setattr(R, "COUNTS_PATH", path("counts.md"))
    monkeypatch.setattr(R, "QUEUE_PATH", path("queue.tsv"))
    monkeypatch.setattr(R, "DONE_PATH", path("queue.done"))
    monkeypatch.setattr(R, "SUBMISSIONS_PATH", path("subs.csv"))
    monkeypatch.setattr(R, "DRAFTS_DIR", path("drafts"))
    monkeypatch.setattr(R, "JD_DIR", path("job-descriptions"))
    os.makedirs(path("job-descriptions"), exist_ok=True)
    ad = "# Ad\n\n" + ("We are looking for an experienced engineer. " * 10)
    (tmp_path / "job-descriptions" / "acme-engineer.md").write_text(ad)
    open(path("apps.csv"), "w").write(",".join(R.FIELDS) + "\n")
    open(path("queue.tsv"), "w").write("")
    open(path("queue.done"), "w").write("")
    open(path("counts.md"), "w").write("total: 0\n")
    open(path("subs.csv"), "w").write(",".join(SUB_FIELDS) + "\n")
    os.makedirs(path("drafts"), exist_ok=True)
    monkeypatch.delenv("QUEUE", raising=False)
    return tmp_path


def _queue(tmp_path, *rows):
    with open(tmp_path / "queue.tsv", "w", encoding="utf-8") as fh:
        for co, role in rows:
            fh.write(f"{co}\t{role}\thttps://example.test/{co}\tcv.docx\tATS\t"
                     f"{R.make_key(co, role)}\n")


def _ledger(tmp_path, company, role):
    with open(tmp_path / "subs.csv", "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SUB_FIELDS)
        w.writerow({"date": "2026-12-04", "company": company, "role": role,
                    "status": "SUBMITTED", "confidence": "verified"})


def test_submitted_drops_the_queue_row(reg):
    _queue(reg, ("Acme", "Engineer"), ("Other", "Manager"))
    R.upsert("Acme", "Engineer", "PREPARED")
    _ledger(reg, "Acme", "Engineer")
    R.upsert("Acme", "Engineer", "SUBMITTED")
    lines = [l for l in open(reg / "queue.tsv", encoding="utf-8") if l.strip()]
    assert len(lines) == 1
    assert "Other" in lines[0]


def test_closed_status_drops_the_queue_row(reg):
    _queue(reg, ("Acme", "Engineer"))
    R.upsert("Acme", "Engineer", "QUEUED")
    R.set_row("Acme", "Engineer", status="CLOSED")
    assert not [l for l in open(reg / "queue.tsv", encoding="utf-8") if l.strip()]


def test_audit_flags_a_settled_queue_row(reg, capsys):
    R.upsert("Acme", "Engineer", "QUEUED")
    R.set_row("Acme", "Engineer", status="REJECTED")
    _queue(reg, ("Acme", "Engineer"))          # put it back, as an old run left it
    rc = R.audit()
    out = capsys.readouterr().out
    assert rc == 1
    assert "queue row already settled (REJECTED)" in out


def test_jd_path_resolves_a_truncated_key(reg):
    full = R.make_key("Acme", "Customer Solutions Engineering Nordics")
    stem = full[:40]
    (reg / "job-descriptions" / f"{stem}.md").write_text(
        "# Ad\n\n" + ("We are looking for an experienced engineer. " * 10))
    found = R.jd_path("Acme", "Customer Solutions Engineering Nordics", key=full)
    assert found and found.endswith(f"{stem}.md")


def test_jd_path_does_not_guess_between_two_prefixes(reg):
    full = R.make_key("Acme", "Customer Solutions Engineering Nordics")
    for stem in (full[:40], full[:42]):
        (reg / "job-descriptions" / f"{stem}.md").write_text(
            "# Ad\n\n" + ("We are looking for an experienced engineer. " * 10))
    assert R.jd_path("Acme", "Customer Solutions Engineering Nordics", key=full) == ""
