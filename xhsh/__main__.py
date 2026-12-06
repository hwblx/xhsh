"""
Execution entry point for python -m xhsh and direct directory execution.

Copyright (c) 2025 hwblx
"""

import sys
from pathlib import Path

# Ensure repository root / package parent directory is on sys.path
package_dir = Path(__file__).resolve().parent
parent_dir = str(package_dir.parent)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from xhsh.view import main

if __name__ == "__main__":
    main()
