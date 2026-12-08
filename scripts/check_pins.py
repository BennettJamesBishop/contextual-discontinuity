"""Fail on dependency/settings drift before running local checks."""
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def check():
    pins = json.loads((ROOT / "configs/runtime-pins.json").read_text())
    if platform.python_version() != pins["python"]:
        raise RuntimeError("Python differs from the validated version")
    for package, version in pins["packages"].items():
        if metadata.version(package) != version:
            raise RuntimeError(f"Package version drift: {package}")
    for package in ("control-tower", "ct-setting-sdk"):
        origin = json.loads(metadata.distribution(package).read_text("direct_url.json"))
        if origin["vcs_info"]["commit_id"] != pins["control_tower"]["commit"]:
            raise RuntimeError(f"Git dependency drift: {package}")
    settings = ROOT / ".settings/linuxarena"
    repositories = [(settings, pins["linuxarena_settings"]["commit"])]
    repositories += [(settings / name, entry["commit"]) for name, entry in pins["environments"].items()]
    for path, commit in repositories:
        actual = subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", str(path), "status", "--porcelain", "--untracked-files=no"], text=True)
        if actual != commit or dirty:
            raise RuntimeError(f"Settings checkout drift: {path.name}")
    for name, key in (("envs.lock.yml", "envs_lock_sha256"), ("uv.lock", "uv_lock_sha256")):
        actual = hashlib.sha256((settings / name).read_bytes()).hexdigest()
        if actual != pins["linuxarena_settings"][key]:
            raise RuntimeError(f"Settings lock drift: {name}")
    print("Validated Python, core package versions, Git origins, settings and all 10 environment pins (Control Tower v6.6.1).")


if __name__ == "__main__":
    check()
