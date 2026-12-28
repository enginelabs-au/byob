# Verify a download

[Mac and Linux 1.3.1](https://github.com/enginelabs-au/byob/releases/tag/v1.3.1) · [Windows 1.3.0](https://github.com/enginelabs-au/byob/releases/tag/v1.3.0) · [SHA-256 checksums](SHA256SUMS.txt) · [Extracted files](../docs/contents.md)

Check the exact filename and compare the entire checksum. A match confirms you downloaded the listed bytes. Check the publisher’s signature separately. If a check fails or a security product blocks the file, stop and [report the details privately](../SECURITY.md).

### Mac

```sh
shasum -a 256 byob-mac-1.3.1.pkg
pkgutil --check-signature byob-mac-1.3.1.pkg
spctl --assess --type install --verbose=2 byob-mac-1.3.1.pkg
```

Expect Campbell Douglas as the Developer ID Installer and acceptance by Gatekeeper. The package is notarised by Apple.

### Windows

```powershell
Get-FileHash .\byob-windows-1.3.0.exe -Algorithm SHA256
Get-AuthenticodeSignature .\byob-windows-1.3.0.exe | Format-List Status,SignerCertificate,TimeStamperCertificate
```

Look for a valid signature. You can also inspect the digital signatures in the file’s properties before running it.

### Linux

Download the matching signature and [public key](byob-public.asc). Confirm the primary fingerprint against an independently trusted copy before importing the key.

```text
86D5 9470 EDEC 94FF BE41  14E4 88FA 79CA A087 4754
```

```sh
gpg --show-keys --fingerprint byob-public.asc
gpg --import byob-public.asc
```

Run the pair for your package.

```sh
sha256sum byob-linux-1.3.1.deb
gpg --verify byob-linux-1.3.1.deb.asc byob-linux-1.3.1.deb

sha256sum byob-linux-1.3.1.rpm
gpg --verify byob-linux-1.3.1.rpm.asc byob-linux-1.3.1.rpm
```
