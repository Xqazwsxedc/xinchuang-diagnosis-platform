"""Read-only verification of the portable AT demo bundle."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_ROOT = ROOT / "apps" / "model-server"


def asset_digest(path: Path) -> str:
    data = path.read_bytes()
    # Git autocrlf must not invalidate portable text assets on Windows.
    if path.suffix in (".py", ".json", ".txt"):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def verify_assets() -> None:
    manifest = json.loads((MODEL_ROOT / "demo" / "assets.json").read_text(encoding="utf-8"))
    for name, expected in manifest["sha256"].items():
        path = MODEL_ROOT / name
        if not path.is_file() or asset_digest(path) != expected:
            raise RuntimeError(f"AT delivery asset missing or checksum mismatch: {name}")


if __name__ == "__main__":
    verify_assets()
    print("AT delivery asset checksums verified")
