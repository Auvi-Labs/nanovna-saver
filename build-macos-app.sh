#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then
    echo "Build NanoVNASaver.app on macOS." >&2
    exit 1
fi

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
