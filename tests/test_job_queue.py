import sys, os, tempfile
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["HGC_DATA_DIR"] = tempfile.mkdtemp()
from src.controller.job_queue import JobQueue

def test_enqueue_and_mark():
    q = JobQueue(max_retries=2)
    t = q.enqueue("hello")
    assert t["status"] == "queued"
    q.mark_in_progress(t["id"])
    assert q.get(t["id"])["status"] == "in_progress"
    q.mark_done(t["id"], result="ok")
    assert q.get(t["id"])["status"] == "done"

def test_failure_retries():
    q = JobQueue(max_retries=2)
    t = q.enqueue("x")
    q.mark_in_progress(t["id"])
    r = q.mark_failed(t["id"], "boom")
    assert r["retry_count"] == 1
    assert r["status"] == "queued"

def test_recovery():
    q = JobQueue(max_retries=2)
    t = q.enqueue("y")
    q.mark_in_progress(t["id"])
    recovered = q.recover()
    assert len(recovered) == 1
    assert q.get(t["id"])["status"] == "queued"
