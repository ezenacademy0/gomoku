#!/usr/bin/env python3
"""Replay the separate stock-release vs development diagnostic; cannot award acceptance."""
from verify_rapfi import main


if __name__ == "__main__":
    raise SystemExit(main(release=True))
