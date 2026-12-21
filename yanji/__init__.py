"""Installed entry point. The standalone reader also works directly from source."""
from pathlib import Path
import sys


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
    try:
        from launch import entry
        return entry(installed=True)
    finally:
        sys.path.pop(0)
