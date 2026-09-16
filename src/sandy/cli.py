"""Compatibility entry point: python -m src.sandy.cli"""
from __future__ import annotations

from src.sandy.interfaces.cli.cli import main

__all__ = ["main"]

if __name__ == "__main__":
    main()
