from importlib.metadata import version

from packaging.version import Version
from PyInstaller.utils.hooks import copy_metadata

release = Version(version("NanoVNASaver"))
analysis = Analysis(
    ["src/NanoVNASaver/__main__.py"],
    pathex=["src"],
    datas=copy_metadata("NanoVNASaver", recursive=True) + [
        ("licenses", "licenses"),
    ],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="NanoVNASaver",
    console=False,
)
app = BUNDLE(
    exe,
    analysis.binaries,
    analysis.datas,
    name="NanoVNASaver.app",
    icon="build/NanoVNASaver.icns",
    bundle_identifier="com.auvilabs.NanoVNASaver",
    version=release.base_version,
    info_plist={
        "CFBundleDisplayName": "NanoVNA Saver",
        "CFBundleVersion": str(release.dev or 1),
    },
)
