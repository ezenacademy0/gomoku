#!/usr/bin/env python3
"""Assemble a hash-checked Rapfi development runtime, never the release-mismatched model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen

NETWORKS = "7eeb19b55219a48138756293f92211a1539bab4d"
BASE_URL = f"https://raw.githubusercontent.com/dotb1ue/rapfi-networks/{NETWORKS}/"
FILES = {
    "config-example/config.toml": "32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c",
    "classical/model210901.bin": "b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af",
    "mix9svq/mix9svqstandard_bs15.bin.lz4": "84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d",
    "mix9svq/mix9svqfreestyle_bsmix.bin.lz4": "6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62",
    "mix9svq/mix9svqrenju_bs15_black.bin.lz4": "7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec",
    "mix9svq/mix9svqrenju_bs15_white.bin.lz4": "a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e",
}


def read_asset(path, source):
    if source is None:
        with urlopen(BASE_URL + path, timeout=45) as request:
            data = request.read(12 * 1024 * 1024)
    else:
        p = source / path
        if not p.is_file():
            p = source / Path(path).name
        data = p.read_bytes()
    if sha256(data).hexdigest() != FILES[path]:
        raise ValueError(f"{path}: expected bytes from Networks {NETWORKS}; check line endings and version")
    return data


def prepare(source, output):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"choose a new runtime directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as d:
        staged = Path(d) / "runtime"
        staged.mkdir()
        for path in FILES:
            (staged / Path(path).name).write_bytes(read_asset(path, source))
        staged.rename(output)
    return {Path(k).name: v for k, v in FILES.items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--download", action="store_true", help="fetch about 40 MB from pinned Networks")
    mode.add_argument("--source", type=Path, help="existing Networks checkout or flat runtime")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(prepare(a.source, a.output), sort_keys=True, indent=2))
