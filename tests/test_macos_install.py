import plistlib
import subprocess
import sys

import pytest

from tools.install_macos import install

pytestmark = pytest.mark.skipif(
    sys.platform != "darwin", reason="macOS bundles"
)


@pytest.fixture
def source(tmp_path):
    app = tmp_path / "Example.app"
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    info = {
        "CFBundleIdentifier": "com.auvilabs.NanoVNASaver",
        "CFBundleExecutable": "Example",
        "CFBundlePackageType": "APPL",
    }
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    executable = contents / "MacOS" / "Example"
    executable.write_text("#!/bin/sh\nexit 0\n")
    executable.chmod(0o755)
    subprocess.run(["codesign", "-s", "-", app], check=True)
    return app


def test_install_and_replace_bundle(source, tmp_path):
    target = tmp_path / "NanoVNA Saver.app"
    install(source, target)
    old_file = target / "Contents" / "obsolete"
    old_file.touch()
    install(source, target)
    assert not old_file.exists()
    subprocess.run(
        ["codesign", "--verify", "--deep", "--strict", target], check=True
    )


def test_failed_verification_keeps_installed_app(source, tmp_path):
    target = tmp_path / "NanoVNA Saver.app"
    install(source, target)
    (source / "Contents" / "MacOS" / "Example").write_text("broken")
    with pytest.raises(subprocess.CalledProcessError):
        install(source, target)
    subprocess.run(
        ["codesign", "--verify", "--deep", "--strict", target], check=True
    )


def test_preserve_unrelated_app(source, tmp_path):
    target = tmp_path / "NanoVNA Saver.app"
    (target / "Contents").mkdir(parents=True)
    info = target / "Contents" / "Info.plist"
    original = plistlib.dumps({"CFBundleIdentifier": "org.example.other"})
    info.write_bytes(original)
    with pytest.raises(SystemExit, match="Refusing to replace"):
        install(source, target)
    assert info.read_bytes() == original
