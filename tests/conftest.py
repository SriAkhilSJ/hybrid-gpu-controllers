import os
import tempfile

# Must run before any test module imports config.settings.
os.environ.setdefault("HGC_DATA_DIR", tempfile.mkdtemp(prefix="hgc-test-"))
os.environ.setdefault("HGC_OPENAI_BASE_URL", "http://example.test/v1")
os.environ.setdefault("HGC_OPENAI_API_KEY", "test-key")
