# Build BYOB

Use Python 3.12 with zlib. Run these commands from a clean checkout. On Linux install dpkg and rpm (including rpmbuild) first and choose a path without spaces.

```sh
python3 -m unittest discover -s tests
python3 stage.py
```

[stage.py](stage.py) creates a fresh `stage/` folder. It builds the application archive, stamps the launchers with its SHA-256 digest and stages the platform files. The release test compares the archive to all four [package inventories](docs/contents.md). Intentional changes to the app will change this digest.

## macOS

With Xcode installed, build the universal launcher and a local development package.

```sh
xcrun clang -fobjc-arc -fblocks -arch x86_64 -arch arm64 -mmacosx-version-min=11.0 \
  -framework Cocoa -framework WebKit packaging/main.m -o stage/BYOB.app/Contents/MacOS/BYOB
productbuild --component stage/BYOB.app /Applications stage/byob.pkg
```

## Linux

The staging command also creates DEB and RPM packages on Linux. Inspect the dependency lists in [stage.py](stage.py) and install with a package manager that resolves them.

## Windows

For cross-compilation on Apple silicon, use Docker and Python 3.12.

```sh
python3 -m venv build/venv
build/venv/bin/python -m pip install ziglang==0.14.1
docker build -f packaging/Windows.Dockerfile -t byob-mingw packaging
docker build -f packaging/NSIS.Dockerfile -t byob-nsis packaging
sh scripts/cross.sh
sh scripts/arm-cross.sh
cp build/BYOB.exe stage/windows/BYOB-x64.exe
cp build/BYOB-arm64-icon.exe stage/windows/BYOB-arm64.exe
cp packaging/BYOB.ico packaging/test.nsi stage/windows/
docker run --rm --network none -v "$PWD/stage/windows:/out" byob-nsis makensis -DVERSION="$(cat VERSION)" test.nsi
```

The release uses [NSIS](packaging/test.nsi). The Inno Setup template is an alternative. The Windows launcher resource in the original 1.3.0 release still reports 1.2.0. The installer and application report 1.3.0. The Microsoft loaders come from Microsoft.Web.WebView2 1.0.4443.33, NuGet SHA-256 `a570cb0767db31c525040c4f889aa32cedbd71ff92d5fc2e0e98b85f9530d44b`. See the [WebView2 licence](packaging/WebView2-LICENSE.txt) and [notices](packaging/WebView2-NOTICE.txt).

## Distribution

Local builds do not include publisher signatures. Use your own signing identities, package identifiers, publisher information and distribution URL for independent releases. Keep credentials outside the source tree. Preserve [licence](LICENSE) and [attribution](NOTICE) notices.

## Desktop release checks

Under [Actions](https://github.com/enginelabs-au/byob/actions), the manual desktop workflow covers Windows, macOS and Ubuntu. The Fedora workflow tests the RPM in a container. Each uses fresh hosted environments, downloads the published installer and starter model, checks the desktop welcome screen, then asks the local service a question. These checks exercise the published version independently of any unshipped source changes.
