"""Compatibility entry point: python -m src.sandy.kernel"""
from __future__ import annotations

from src.sandy.core.kernel import SandyKernel, create_kernel, main

__all__ = ["SandyKernel", "create_kernel", "main"]

if __name__ == "__main__":
    main()
