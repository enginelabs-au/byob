# BYOB · Bring Your Own Brain

A free desktop AI assistant that runs on your computer. Ask a question, draft a reply or work through code, even when you’re offline. No account or API key needed for local chat.

**[Get BYOB](https://camdouglas.com/byob)** · [BYOB 1.3.1](https://github.com/enginelabs-au/byob/releases/tag/v1.3.1) · [What gets installed](docs/setup.md) · [Verify a download](verification/README.md)

## Your first chat

1. Install BYOB for Mac, Windows or Linux and open the app.
2. Choose **Install starter chat**. The first setup needs internet and about 4 GB of free space. The starter model alone is 2.74 GB.
3. Ask a question. You can disconnect once setup finishes.

Start with 8 GB of RAM. Add larger models, image support or dictation from the library when you need them. Each extra has its own download.

## Before you install

| Platform | Package | Where to look |
| --- | --- | --- |
| Mac | PKG for Apple silicon and Intel | [Mac app](packaging/main.m) · [First launch](src/mac) |
| Windows | EXE for x64 and ARM64 | [Installer](packaging/test.nsi) · [First launch](src/windows) |
| Debian or Ubuntu | DEB | [Package builder](stage.py) · [First launch](src/linux) |
| Fedora | RPM | [Package builder](stage.py) · [First launch](src/linux) |

[See every packaged file](docs/contents.md) or browse the [desktop interface](src/application/app/byob.js), [local chat service](src/application/app/service.py) and [model catalogue](src/application/app/models.json).

[BYOB 1.3.1 source](https://github.com/enginelabs-au/byob/tree/v1.3.1)

## For contributors

[Build and test locally](BUILD.md) · [Report a security issue](SECURITY.md) · [GPLv3 only](LICENSE) · [Credits](NOTICE)

Copyright © 2026 Campbell John Douglas, Engine Labs. Third-party components and models retain their own licences.
