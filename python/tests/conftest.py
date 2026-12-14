import os
import sys

# Prefer an installed distribution (e.g. the built wheel under test). Fall back
# to the source tree so `pytest` works without `pip install -e .`.
try:
    import mcp_multiauth  # noqa: F401
except ModuleNotFoundError:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
