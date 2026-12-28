#!/usr/bin/env python3
"""Validate the SPIR-V embedded by the compositor build, without a GPU."""
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from test_ycbcr_samplers import read_words


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: test_shader_modules.py BUILD/src/gamescope.p SHADER...")
    validator = shutil.which("spirv-val")
    if not validator:
        print("spirv-val unavailable, cannot validate shader modules")
        return 77

    directory = Path(sys.argv[1])
    for source in sys.argv[2:]:
        header = directory / (Path(source).stem + ".h")
        words = read_words(header)
        # CVulkanDevice requires Vulkan 1.2 and enables scalarBlockLayout.
        result = subprocess.run([validator, "--target-env", "vulkan1.2", "--scalar-block-layout", "-"],
                                input=struct.pack(f"<{len(words)}I", *words))
        if result.returncode:
            raise SystemExit(f"{header}: SPIR-V validation failed")
    print(f"Validated {len(sys.argv) - 2} shader modules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
