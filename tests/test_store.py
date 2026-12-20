import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import tempfile
os.environ["HGC_DATA_DIR"] = tempfile.mkdtemp()
from src.state import store

def test_create_and_get():
    store.init_db()
    t = store.create_task("t1", "desc")
    assert t["id"] == "t1"
    assert store.get_task("t1")["status"] == "queued"

def test_update_and_list():
    store.init_db()
    store.create_task("t2", "d2")
    store.update_task("t2", status="done", result={"x": 1})
    assert store.get_task("t2")["status"] == "done"
    assert store.get_task("t2")["result"] == {"x": 1}
    assert any(t["id"] == "t2" for t in store.list_tasks())

def test_checkpoint():
    store.init_db()
    store.create_task("t3", "d3")
    cid = store.add_checkpoint("t3", {"step": 1})
    assert cid > 0
    assert store.latest_checkpoint("t3") == {"step": 1}

def test_quota():
    store.init_db()
    store.set_quota("p", "gpu_hours", 5.0, 1.0)
    assert store.get_quota("p", "gpu_hours")["limit_val"] == 5.0
    store.increment_usage_quota("p", "gpu_hours", 0.5)
    assert store.get_quota("p", "gpu_hours")["used"] == 1.5
