# Inside the installers

These files were extracted from the [signed release](https://github.com/enginelabs-au/byob/releases/tag/v1.3.0). Each digest covers one extracted file. The [release checksums](../verification/SHA256SUMS.txt) cover the downloads themselves.

Each package contains the same Python archive, `byob.pyz`. Its [source](../src/application) includes the interface, model catalogue, transfer logic and local chat service. Files downloaded after setup starts are listed [separately](setup.md).

## macOS

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `/Applications/BYOB.app/Contents/Info.plist` | 742 | `b12936be2f64ec92da8ddaccc4cc78e525365c7fab8ee1331c676498d2042f18` |
| `/Applications/BYOB.app/Contents/MacOS/BYOB` | 213136 | `0854e4b4216c6f88d5eba991a7f2c2eef6065e4701525fcdcd19ce447be03791` |
| `/Applications/BYOB.app/Contents/Resources/BYOB.icns` | 146601 | `77d7b66128c11b65b54e92ff33a6f1b667e624b8f2434d52e2466bf4495745ff` |
| `/Applications/BYOB.app/Contents/Resources/byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `/Applications/BYOB.app/Contents/Resources/byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `/Applications/BYOB.app/Contents/Resources/byob-files/byob.pyz` | 306025 | `3f81476f228dad0ded6a84cafd4b1a280d28ffdebc31dfcb86b39b536b404d1f` |
| `/Applications/BYOB.app/Contents/Resources/byob-mac.sh` | 3420 | `53f544e3802475387d69a40341209195c30d13e3eb589bff09c5292683554d69` |
| `/Applications/BYOB.app/Contents/_CodeSignature/CodeResources` | 3422 | `9f7c493f888613d7a503b75673d540a18a0df9d95b5a40bc8f1b3371447cead5` |

## Windows

The installer selects one launcher for the computer. Both architectures are listed here. NSIS uses the plugin files during setup. The [installation script](../packaging/test.nsi) also lists shortcuts, registry entries and removal steps.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `$PLUGINSDIR/System.dll` | 12288 | `8b4c47c4cf5e76ec57dd5a050d5acd832a0d532ee875d7b44f6cdaf68f90d37c` |
| `$PLUGINSDIR/modern-wizard.bmp` | 26494 | `3ad2dc318056d0a2024af1804ea741146cfc18cc404649a44610cbf8b2056cf2` |
| `$PLUGINSDIR/nsDialogs.dll` | 9728 | `b1350f487692057c8ffde75dcc55287a52a3272240d4d4912f24464b27551fc0` |
| `BYOB.exe (ARM64)` | 60744 | `f4063c93ea4eb8abe42f7f4353017c3154cb7cb5e2e90b493a3c9fac47e815ac` |
| `BYOB.exe (x64)` | 77648 | `d213df7c4cf60464e0f916ee654b34d32b67fa4bc1b8f67a0fadbcfd147be5c9` |
| `Uninstall.exe` | 84200 | `f215e4b39ecbcecd922fcd768cab5085019c8e58e5dfa04f5ef54f027e224f62` |
| `byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `byob-files/WebView2-LICENSE.txt` | 1487 | `0af8f1b807512aae39c2ac1aa4d0cae65cabecb6fd554b8439a5162a0d6eca55` |
| `byob-files/WebView2-NOTICE.txt` | 3894 | `106423785c5b7eba0a8e61d1837f2132e9c828e20ad530f565d981c1df60dd90` |
| `byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `byob-files/byob.pyz` | 306025 | `3f81476f228dad0ded6a84cafd4b1a280d28ffdebc31dfcb86b39b536b404d1f` |
| `byob-files/loader-arm64.dll` | 180080 | `15afef357461db3a8e775c924f709b6d57c721227b9ae01ac9dc87ea4d02f0f3` |
| `byob-files/loader-x64.dll` | 195440 | `dd047a017443d2464760e48a135908e95a87d4b2a08e12e2b60ce54d94596044` |
| `byob-windows.cmd` | 4653 | `b5b3ea48017bb8d3afd9dd21cb53cd7b5d2e8c9e3f60a608e46e9514a79059c0` |

## Debian and Ubuntu

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `/usr/lib/byob-digital/byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `/usr/lib/byob-digital/byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `/usr/lib/byob-digital/byob-files/byob.pyz` | 306025 | `3f81476f228dad0ded6a84cafd4b1a280d28ffdebc31dfcb86b39b536b404d1f` |
| `/usr/lib/byob-digital/byob-linux.sh` | 3510 | `7aba9edcf2d33355cd3fa297c2b90541482931bd8eff3c6b39fa6e90e5ab7cbb` |
| `/usr/share/applications/org.byob.digital.desktop` | 202 | `2a5f90b4475c99b29874ef99be18438baa8bb7a162aa5a3d8ea1d4c56ed7e37c` |
| `/usr/share/icons/hicolor/scalable/apps/org.byob.digital.svg` | 261 | `3a354d81b4de4bfc2d894093e5699c0b6ee9bc3a49b5b48c44d8a583b388cbf4` |

## Fedora

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `/usr/lib/byob-digital/byob-files/LICENSE.txt` | 35149 | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |
| `/usr/lib/byob-digital/byob-files/byob-address.txt` | 32 | `f041b19a696cfbed79b4ff4358ec7c43515ac7cdd814bea85664a435d2d209b6` |
| `/usr/lib/byob-digital/byob-files/byob.pyz` | 306025 | `3f81476f228dad0ded6a84cafd4b1a280d28ffdebc31dfcb86b39b536b404d1f` |
| `/usr/lib/byob-digital/byob-linux.sh` | 3510 | `7aba9edcf2d33355cd3fa297c2b90541482931bd8eff3c6b39fa6e90e5ab7cbb` |
| `/usr/share/applications/org.byob.digital.desktop` | 202 | `2a5f90b4475c99b29874ef99be18438baa8bb7a162aa5a3d8ea1d4c56ed7e37c` |
| `/usr/share/icons/hicolor/scalable/apps/org.byob.digital.svg` | 261 | `3a354d81b4de4bfc2d894093e5699c0b6ee9bc3a49b5b48c44d8a583b388cbf4` |
