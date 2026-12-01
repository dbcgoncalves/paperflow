#!/usr/bin/env python3
"""Start PaperFlow:  python run_paperflow.py [project.paper.json]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paperflow.app import main  # noqa: E402

if __name__ == "__main__":
    main()
