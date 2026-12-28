"""First-run test without publishing a development binary."""
import os
from pathlib import Path
from desktop import first_chat

if __name__ == "__main__":
    if os.getenv("RUNNER_ENVIRONMENT") != "github-hosted" or os.name != "nt":
        raise SystemExit("Needs a fresh hosted Windows runner.")
    profile = Path(os.environ["LOCALAPPDATA"]) / "byob-digital"
    if profile.exists():
        raise RuntimeError("Expected a clean profile")
    first_chat(Path("stage/windows/BYOB.exe").resolve(), profile)
