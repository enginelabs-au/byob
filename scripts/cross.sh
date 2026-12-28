#!/bin/sh
set -eu
docker run --rm --network none -v "$PWD/packaging:/src:ro" -v "$PWD/build:/out" -w /src byob-mingw sh -ec '
x86_64-w64-mingw32-windres launcher.rc -O coff -o /out/icon.o
x86_64-w64-mingw32-gcc -municode -mwindows -Os -s -Wl,--no-insert-timestamp launcher.c -lgdi32 /out/icon.o -o /out/BYOB.exe
x86_64-w64-mingw32-objdump -p /out/BYOB.exe | grep -E "Subsystem|DLL Name"'
