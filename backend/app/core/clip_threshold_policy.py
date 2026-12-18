"""Packaged subset of reviewed C4 decision; no runtime threshold override."""
import json
from pathlib import Path

POLICY = json.loads(Path(__file__).with_suffix('.json').read_bytes())
