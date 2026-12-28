# What gets installed

[Installer contents](contents.md) · [Verify your copy](../verification/README.md) · [Back to BYOB](../README.md)

## 1. Install the desktop app

Quit any running copy before upgrading. Pick the installer for your computer from the [release page](https://github.com/enginelabs-au/byob/releases/latest).

| Platform | What changes | Local data folder |
| --- | --- | --- |
| macOS | Apple Installer puts BYOB.app in Applications. The package contains no preinstall or postinstall scripts. The desktop window uses system WebKit. | `~/Library/Application Support/byob-digital` |
| Windows 10 or later | Setup installs in `%LOCALAPPDATA%\Programs\BYOB`, adds a Start menu shortcut and registers an uninstaller. The desktop shortcut is optional. Microsoft Edge WebView2 Runtime is required. | `%LOCALAPPDATA%\byob-digital` |
| Debian, Ubuntu or Fedora | Open the package with your distribution’s package manager to install dependencies including PyGObject and WebKitGTK 4.1. Files go in `/usr/lib/byob-digital` with a desktop menu entry and icon. ARM64 requires glibc 2.38 or later. | `$XDG_DATA_HOME/byob-digital` or `~/.local/share/byob-digital` |

All three support x64 and ARM64. Hardware and system libraries affect which optional models work.

## 2. Open BYOB

The launcher checks the [application archive](../src/application) and downloads a private Python runtime from Python Build Standalone on first launch. It verifies the archive and interpreter before use. [Runtime downloads](../src/application/app/bootstrap.json) · [Interpreter checksums](../src/interpreters.json)

The desktop window connects to a local service on a random loopback port. Requests use a per-session credential. The interface runs inside the app. External links can open your browser.

## 3. Start chatting

Choose **See files and sources** to inspect downloads before installing starter chat. BYOB uses llama.cpp to run Qwen3.5 4B locally. You can import a compatible model library instead of downloading the same weights again.

Chat inference runs on your device. Setup, updates and optional downloads use the network. The [model catalogue](../src/application/app/models.json) lists publishers, file sizes, licences and checksums. The [network code](../src/application/app/network.py) handles verification and interrupted transfers. Review optional integrations separately before granting access to your files.

## Remove BYOB

Turn off any scheduled checks you enabled in BYOB, then quit. On Mac, move the app to the Bin. On Windows, use Installed apps. On Linux, remove the `byob-digital` package. Your local data folder and any separately chosen model library may remain. Back up anything you want to keep before deleting data.
