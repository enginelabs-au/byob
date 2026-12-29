# Inside the installers

All four installers contain [BYOB 1.3.1](https://github.com/enginelabs-au/byob/releases/tag/v1.3.1).

Each digest below covers an extracted file. The [download checksums](../verification/SHA256SUMS.txt) cover the installers. See the [application source](../src/application) and [first-run downloads](setup.md).

## macOS 1.3.1

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `/Applications/BYOB.app/Contents/Info.plist` | 742 | `000f7c3d0b8b30ff73b146d40d34e7dd5f8e6831bb163d6b20702218d10dd2f4` |
| `/Applications/BYOB.app/Contents/MacOS/BYOB` | 233680 | `c850445f6e86d33c8bdb1b3d2fa47e636d97a0ed693aa415d6ee5f33e1c1f526` |
| `/Applications/BYOB.app/Contents/Resources/BYOB.icns` | 146601 | `77d7b66128c11b65b54e92ff33a6f1b667e624b8f2434d52e2466bf4495745ff` |
| `/Applications/BYOB.app/Contents/Resources/byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `/Applications/BYOB.app/Contents/Resources/byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `/Applications/BYOB.app/Contents/Resources/byob-files/byob.pyz` | 310625 | `b444720df4dcedeb2f8a7cf25bec051cd2772b736f392ed5edda0e40ef335b61` |
| `/Applications/BYOB.app/Contents/Resources/byob-mac.sh` | 3430 | `68756f718f384e6cdd1bdd3ae77d91547dd3cab34e9c370756c28d5e09d73c15` |
| `/Applications/BYOB.app/Contents/_CodeSignature/CodeResources` | 3422 | `8731ca3f66ed74b93d155363d3734a3246710597d57185ba6c88a5cff946c23b` |

## Windows 1.3.1

The installer selects one launcher for the computer. Both architectures are listed here. NSIS uses the plugin files during setup. The [installation script](../packaging/test.nsi) also lists shortcuts, registry entries and removal steps.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `$PLUGINSDIR/System.dll` | 12288 | `8b4c47c4cf5e76ec57dd5a050d5acd832a0d532ee875d7b44f6cdaf68f90d37c` |
| `$PLUGINSDIR/modern-wizard.bmp` | 26494 | `3ad2dc318056d0a2024af1804ea741146cfc18cc404649a44610cbf8b2056cf2` |
| `$PLUGINSDIR/nsDialogs.dll` | 9728 | `b1350f487692057c8ffde75dcc55287a52a3272240d4d4912f24464b27551fc0` |
| `BYOB.exe (ARM64)` | 78160 | `d526edafc97c8a5b64d5072fb33f46e4a74c7bba2e6398d4cbdd534c5ea0d2ec` |
| `BYOB.exe (x64)` | 82256 | `1b2aed40e2f4948764311c64829f9033980b2f3215915e4d12331ac4552d1ee9` |
| `Uninstall.exe` | 84200 | `60575065a5224d8be1c2549699566c5a2051423e1926139bf612ac990043a9ac` |
| `byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `byob-files/WebView2-LICENSE.txt` | 1487 | `0af8f1b807512aae39c2ac1aa4d0cae65cabecb6fd554b8439a5162a0d6eca55` |
| `byob-files/WebView2-NOTICE.txt` | 3894 | `106423785c5b7eba0a8e61d1837f2132e9c828e20ad530f565d981c1df60dd90` |
| `byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `byob-files/byob.pyz` | 310625 | `b444720df4dcedeb2f8a7cf25bec051cd2772b736f392ed5edda0e40ef335b61` |
| `byob-files/loader-arm64.dll` | 180080 | `15afef357461db3a8e775c924f709b6d57c721227b9ae01ac9dc87ea4d02f0f3` |
| `byob-files/loader-x64.dll` | 195440 | `dd047a017443d2464760e48a135908e95a87d4b2a08e12e2b60ce54d94596044` |
| `byob-windows.cmd` | 4573 | `d1d6b354a1d1be7ee235a15b71ad715416a9e880701bd78f71b55ccd911d5ab4` |

## Debian and Ubuntu 1.3.1

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `/usr/lib/byob-digital/byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `/usr/lib/byob-digital/byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `/usr/lib/byob-digital/byob-files/byob.pyz` | 310625 | `b444720df4dcedeb2f8a7cf25bec051cd2772b736f392ed5edda0e40ef335b61` |
| `/usr/lib/byob-digital/byob-linux.sh` | 3775 | `ecead4ddb27ab45964928b7059d0c996c3d24975bef6971105f9c26898ac21be` |
| `/usr/share/applications/org.byob.digital.desktop` | 203 | `8d316eadbd3b35e87152aefb06b090c618235b870f3d96c14ebf3d9c12cb5c70` |
| `/usr/share/icons/hicolor/scalable/apps/org.byob.digital.svg` | 261 | `3a354d81b4de4bfc2d894093e5699c0b6ee9bc3a49b5b48c44d8a583b388cbf4` |

## Fedora 1.3.1

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `/usr/lib/byob-digital/byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `/usr/lib/byob-digital/byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `/usr/lib/byob-digital/byob-files/byob.pyz` | 310625 | `b444720df4dcedeb2f8a7cf25bec051cd2772b736f392ed5edda0e40ef335b61` |
| `/usr/lib/byob-digital/byob-linux.sh` | 3775 | `ecead4ddb27ab45964928b7059d0c996c3d24975bef6971105f9c26898ac21be` |
| `/usr/share/applications/org.byob.digital.desktop` | 203 | `8d316eadbd3b35e87152aefb06b090c618235b870f3d96c14ebf3d9c12cb5c70` |
| `/usr/share/icons/hicolor/scalable/apps/org.byob.digital.svg` | 261 | `3a354d81b4de4bfc2d894093e5699c0b6ee9bc3a49b5b48c44d8a583b388cbf4` |
