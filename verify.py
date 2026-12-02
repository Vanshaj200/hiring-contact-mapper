"""Compatibility entry point: python verify.py [--tracker data/tracker.csv]."""

import sys

from hcm.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["verify", *sys.argv[1:]]))
