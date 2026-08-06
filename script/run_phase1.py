from __future__ import annotations

import sys
import os

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from pipelines.phase1 import main


if __name__ == "__main__":
    main()