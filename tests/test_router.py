import sys, os, tempfile
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["HGC_DATA_DIR"] = tempfile.mkdtemp()
from src.router.cloud_router import CloudRouter
from src.router import providers as P

def test_discover():
    cr = CloudRouter()
    d = cr.discover()
    assert len(d) > 0
    assert any(x["name"] == "colibri-local" for x in d)

def test_select_local():
    cr = CloudRouter()
    assert cr.select() == "colibri-local"

def test_free_gpu_not_available():
    cr = CloudRouter()
    a = cr.activate("google-colab-free")
    assert a["ok"] is False

def test_colibri_available():
    cr = CloudRouter()
    a = cr.activate("colibri-local")
    assert a["ok"] is True

def test_monitor():
    cr = CloudRouter()
    m = cr.monitor()
    assert "providers" in m
