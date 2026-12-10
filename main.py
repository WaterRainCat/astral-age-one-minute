#!/usr/bin/env python3
"""Entrypoint for the Astral Age Sprint entry (make.fun, program/v1).

Copies the entry's still sheet (keyframes.jpg, 8 stills sampled from
video.mp4) to /output/entry.png and prints its path. Standard library only.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                       "entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(os.path.join(HERE, "keyframes.jpg"), out)
    print(out)


if __name__ == "__main__":
    main()
