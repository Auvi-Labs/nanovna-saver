"""Install a verified macOS bundle without merging files from older builds."""

import ctypes
import os
import plistlib
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

RENAME_SWAP = 0x00000002  # macOS <sys/stdio.h>


def bundle_id(app: Path) -> str:
    with (app / "Contents/Info.plist").open("rb") as info:
        return plistlib.load(info)["CFBundleIdentifier"]


def install(source: Path, destination: Path) -> None:
    # Stage on the destination volume so the final rename is atomic.
    with TemporaryDirectory(
        dir=destination.parent, prefix=".NanoVNASaver-"
    ) as tmp:
        staged = Path(tmp) / destination.name
        subprocess.run(["ditto", source, staged], check=True)
        subprocess.run(
            ["codesign", "--verify", "--deep", "--strict", staged], check=True
        )
        if destination.is_symlink() or (
            destination.exists() and bundle_id(destination) != bundle_id(staged)
        ):
            raise SystemExit(
                f"Refusing to replace a different app at {destination}"
            )
        if not destination.exists():
            staged.rename(destination)
            return

        # Exchange whole bundles. The old one is now in the temporary directory.
        swap = ctypes.CDLL(None, use_errno=True).renamex_np
        if swap(os.fsencode(staged), os.fsencode(destination), RENAME_SWAP):
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), destination)


if __name__ == "__main__":
    install(Path(sys.argv[1]), Path(sys.argv[2]))
