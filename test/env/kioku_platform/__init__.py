"""Stand-in for Kioku's iOS platform module (tests only)."""
import tempfile

_DOCS = tempfile.mkdtemp(prefix="kc-test-docs-")  # each test run its own Documents


def documents_dir() -> str:
    return _DOCS
