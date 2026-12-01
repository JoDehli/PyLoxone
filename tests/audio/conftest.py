"""Synthetic audio fixtures; do not collect support modules as test suites."""
from pathlib import Path
import os
import sys
ROOT=Path(__file__).resolve().parents[2]
os.environ.setdefault('PORT_HOST',str(ROOT))
sys.path.insert(0,str(Path(__file__).parent))
sys.path.insert(0,str(Path(__file__).parent/'support'))
collect_ignore=['support']
