# What gets installed

[Installer contents](contents.md) · [Verify your copy](../verification/README.md) · [Back to BYOB](../README.md)

## 1. Install the desktop app

Quit any running copy before upgrading. Mac and Linux use 1.3.1. For Windows, follow the [1.3.0 instructions](https://github.com/enginelabs-au/byob/blob/v1.3.0/docs/setup.md). Pick the installer for your computer from the [release page](https://camdouglas.com/byob).

| Platform | What changes | Local data folder |
| --- | --- | --- |
| macOS | Apple Installer puts BYOB.app in Applications. The package contains no preinstall or postinstall scripts. The desktop window uses system WebKit. | `~/Library/Application Support/byob-digital` |
| Windows 10 or later | Setup installs in `%LOCALAPPDATA%\Programs\BYOB`, adds a Start menu shortcut and registers an uninstaller. The desktop shortcut is optional. Microsoft Edge WebView2 Runtime is required. | `%LOCALAPPDATA%\byob-digital` |
| Debian, Ubuntu or Fedora | Open the package with your distribution’s package manager to install dependencies including PyGObject and WebKitGTK 4.1. Files go in `/usr/lib/byob-digital` with a desktop menu entry and icon. ARM64 requires glibc 2.38 or later. | `$XDG_DATA_HOME/byob-digital` or `~/.local/share/byob-digital` |

All three support x64 and ARM64. Hardware and system libraries affect which optional models work.

## 2. Open BYOB

The launcher checks the [application archive](../src/application) and downloads a private Python runtime from Python Build Standalone on first launch. It verifies the archive and interpreter before use. [Runtime downloads](../src/application/app/bootstrap.json) · [Interpreter checksums](../src/interpreters.json)

The desktop window connects to a local service on a random loopback port. Requests use a per-session credential. The interface runs inside the app. The spinner shows an estimated wait when the runtime transfer is likely to take more than five seconds. Source links stay inside BYOB during setup.

## 3. Start chatting

Choose **See files and sources** to inspect downloads before installing starter chat. BYOB uses llama.cpp to run Qwen3.5 4B locally. You can import a compatible model library instead of downloading the same weights again.

Chat inference runs on your device. Setup, updates and optional downloads use the network. The [model catalogue](../src/application/app/models.json) lists publishers, file sizes, licences and checksums. The [network code](../src/application/app/network.py) handles verification and interrupted transfers. Review optional integrations separately before granting access to your files.

## 4. Use Hermes on Mac and Linux (optional)

Choose **Add Hermes** during setup, review the download, then choose **Finish setup and open Hermes** once both checks pass. You can also add it later from the library. Keep BYOB open while Hermes guides you through its own setup in your terminal. You can leave optional connections off.

If you cancel, open Hermes again to resume setup. After setup, it opens directly in chat. BYOB gives Hermes a larger local context window on demand, so the first response can take longer.

## Remove BYOB

Turn off any scheduled checks you enabled in BYOB, then quit. On Mac, move the app to the Bin. On Windows, use Installed apps. On Linux, remove the `byob-digital` package. Your local data folder and any separately chosen model library may remain. Back up anything you want to keep before deleting data.
