"""Manual release check for a fresh, disposable GitHub-hosted desktop."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import urllib.request


def checked(*args):
    subprocess.run(args, check=True, timeout=240)


def wait_until(predicate, seconds, message):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(1)
    raise RuntimeError(message)


def install():
    stem, suffix = {
        "win32": ("windows", "exe"),
        "darwin": ("mac", "pkg"),
        "linux": ("linux", "deb"),
    }[sys.platform]
    hashes = Path("verification/SHA256SUMS.txt").read_text().splitlines()
    name = next(line.split()[1] for line in hashes
                if line.split()[1].startswith(f"byob-{stem}-") and line.endswith("." + suffix))
    version = name.removeprefix(f"byob-{stem}-").removesuffix("." + suffix)
    url = f"https://github.com/enginelabs-au/byob/releases/download/v{version}/{name}"
    digest = next(line.split()[0] for line in hashes if line.split()[1] == name)
    dest = Path(os.environ["RUNNER_TEMP"]) / name
    checked("curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL", "--retry", "2", "-o", dest, url)
    if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise RuntimeError("Release checksum mismatch")
    print("Verified", name, platform.machine())
    if sys.platform == "win32":
        base = Path(os.environ["LOCALAPPDATA"])
        app = base / "Programs/BYOB/BYOB.exe"
        data = base / "byob-digital"
        if app.exists() or data.exists():
            raise RuntimeError("Expected a clean Windows machine")
        os.environ["INSTALLER"] = str(dest)
        checked("pwsh", "-NoProfile", "-Command",
                "if ((Get-AuthenticodeSignature -LiteralPath $env:INSTALLER).Status -ne 'Valid') { exit 1 }")
        checked(dest, "/S")
        checked(dest, "/S")
    elif sys.platform == "darwin":
        data = Path.home() / "Library/Application Support/byob-digital"
        app = Path("/Applications/BYOB.app/Contents/MacOS/BYOB")
        if app.exists() or data.exists():
            raise RuntimeError("Expected a clean Mac")
        checked("pkgutil", "--check-signature", dest)
        checked("spctl", "--assess", "--type", "install", dest)
        checked("sudo", "installer", "-pkg", dest, "-target", "/")
        checked("codesign", "--verify", "--deep", "--strict", "/Applications/BYOB.app")
    else:
        app = Path("/usr/lib/byob-digital/byob-linux.sh")
        data = Path.home() / ".local/share/byob-digital"
        if app.exists() or data.exists():
            raise RuntimeError("Expected a clean Linux machine")
        checked("gpg", "--import", "verification/byob-public.asc")
        checked("gpg", "--verify", f"verification/{name}.asc", dest)
        checked("sudo", "apt-get", "install", "-y", str(dest))
    return app, data


def first_chat(app, data):
    # The embedded view writes a marker only after the authenticated page loads.
    with subprocess.Popen([app], env=dict(os.environ, BYOB_UI_TEST="1"),
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            wait_until(lambda: (data / "ui-ready.json").is_file() or child.poll() is not None,
                       180, "Desktop launch timed out")
            if child.poll() is not None:
                raise RuntimeError("Desktop exited before first launch")
            run = json.loads((data / "running.json").read_text())
            local = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            def call(path, body=None):
                request = urllib.request.Request(
                    f"http://127.0.0.1:{int(run['port'])}/{path}",
                    data=None if body is None else json.dumps(body).encode(),
                    headers={"Authorization": "Bearer " + run["key"]})
                with local.open(request, timeout=150) as response:
                    return json.load(response)

            if call("state")["settings"]["begun"]:
                raise RuntimeError("Setup was already complete")
            print("Desktop welcome screen ready")
            call("start", {"updates": False})

            def ready():
                state = call("state")
                if state["condition"] == "failed":
                    for job in state["jobs"]:
                        if job["state"] == "error":
                            print("Failed component", job["id"], "bytes received", job["received"])
                    raise RuntimeError("Starter setup failed")
                return state["ready"]

            wait_until(ready, 480, "Starter chat timed out")
            print("Runtime and starter model ready")
            call("preferences", {"version": "auto", "finish": True})
            answer = call("chat", {"text": "What is two plus three? Reply with one digit.", "model": "lite"})
            if "5" not in answer["text"]:
                raise RuntimeError("Unexpected starter response")
            print("First chat answered correctly")
            call("quit", {})
            if child.wait(timeout=30) != 0:
                raise RuntimeError("Desktop did not quit cleanly")
        finally:
            if child.poll() is None:
                child.terminate()


if __name__ == "__main__":
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Use the manual workflow on disposable hosted runners only.")
    executable, profile = install()
    first_chat(executable, profile)
    if sys.platform == "win32":
        checked(executable.with_name("Uninstall.exe"), "/S")
        wait_until(lambda: not executable.exists(), 30, "Windows removal failed")
    elif sys.platform == "linux":
        checked("sudo", "apt-get", "remove", "-y", "byob-digital")
    print("Desktop check passed")
