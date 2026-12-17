#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then
    echo "Build NanoVNASaver.app on macOS." >&2
    exit 1
fi

# Render the shared vector at every standard and Retina app icon size.
iconset=build/NanoVNASaver.iconset
mkdir -p "$iconset"
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        pixels=$((size * scale))
        name="icon_${size}x${size}"
        if [[ $scale == 2 ]]; then
            name+=@2x
        fi
        sips -s format png -z "$pixels" "$pixels" \
            src/NanoVNASaver/Windows/ui/icon.svg \
            --out "$iconset/$name.png" >/dev/null
    done
done
iconutil -c icns "$iconset" -o build/NanoVNASaver.icns

# Keep the build interpreter separate from the developer's virtual environment.
export UV_PROJECT_ENVIRONMENT="$PWD/build/macos-venv"
uv run --locked --python 3.12 --reinstall-package NanoVNASaver \
    pyinstaller --clean --noconfirm macos.spec

app=dist/NanoVNASaver.app
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/NanoVNASaver" --version
archive="dist/NanoVNASaver-$(uname -m).zip"
ditto -c -k --keepParent "$app" "$archive"
echo "Built $app and $archive"

installed="/Applications/NanoVNA Saver.app"
"$UV_PROJECT_ENVIRONMENT/bin/python" src/tools/install_macos.py "$app" "$installed"

# Prefer the installed copy over the build folder in Launch Services and Spotlight.
registrar=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
"$registrar" -u "$PWD/$app" || true
"$registrar" -f "$installed"
mdimport -i "$installed"
echo "Installed $installed"
if pgrep -f "^$installed/Contents/MacOS/NanoVNASaver" >/dev/null; then
    echo "Quit and reopen NanoVNA Saver when ready to use the new build."
fi
