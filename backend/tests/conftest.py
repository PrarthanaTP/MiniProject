"""Point the app at a throw-away data dir BEFORE it is imported. Vectors and LLM are off."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="onboarding-test-")
os.environ["DATA_DIR"] = _tmp
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["USE_VECTORS"] = "false"
os.environ["GEMINI_API_KEY"] = ""
