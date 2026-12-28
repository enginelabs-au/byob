#!/bin/sh
set -eu
docker run --rm --network none -v "$PWD/packaging:/src:ro" -v "$PWD/build:/out" -w /src byob-mingw x86_64-w64-mingw32-windres launcher.rc -O res -o /out/byob.res
cd packaging
../build/venv/bin/python -m ziglang cc -target aarch64-windows-gnu -Os -municode -Wl,--subsystem,windows launcher.c -lgdi32 ../build/byob.res -o ../build/BYOB-arm64-icon.exe
file ../build/BYOB-arm64-icon.exe
