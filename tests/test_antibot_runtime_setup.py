"""Contract checks for the repo-managed optional anti-bot runtime."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "setup_antibot_runtimes.py"
MANIFEST = ROOT / "references" / "antibot-runtime.json"


def _load():
    spec = importlib.util.spec_from_file_location("setup_antibot_runtimes", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_manifest_pins_the_android_validated_runtime():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert data["schema"] == "antibot-runtime-v1"
    systems = {row["name"]: row for row in data["system_packages"]}
    packages = {row["name"]: row for row in data["python_packages"]}
    assert systems["xvfb"]["binary"] == "Xvfb"
    assert packages["nodriver"]["version"] == "0.50.99"
    assert packages["scrapper-tool"]["version"] == "4.8.0"
    browser = data["browser"]
    assert browser["package"] == "patchright"
    assert browser["package_version"] == "1.64.4"
    assert str(browser["chromium_revision"]) == "1248"
    assert browser["install_args"] == ["-m", "patchright", "install", "chromium"]


def test_check_reports_each_managed_item(monkeypatch):
    mod = _load()
    monkeypatch.setattr(mod, "_patchright_version", lambda: "1.64.4")
    monkeypatch.setattr(mod, "_patchright_chromium_revision", lambda: "1248")
    monkeypatch.setattr(mod, "_browser_candidates", lambda revision: [Path("/tmp/chrome")])
    monkeypatch.setattr(mod, "_package_present", lambda module: True)
    monkeypatch.setattr(mod.importlib.metadata, "version",
                        lambda name: {"nodriver": "0.50.99", "scrapper-tool": "4.8.0"}.get(name, "1.64.4"))
    monkeypatch.setattr(mod.shutil, "which", lambda name: "/usr/bin/Xvfb" if name == "Xvfb" else None)
    report = mod.check()
    names = {item["name"] for item in report["items"]}
    assert names == {"xvfb", "nodriver", "scrapper-tool", "patchright-chromium"}
    assert report["ok"] is True
    browser = next(i for i in report["items"] if i["kind"] == "browser")
    assert browser["chromium_revision"] == "1248" and browser["path"] == str(Path("/tmp/chrome"))


def test_install_uses_the_pinned_commands_and_skips_present_items(monkeypatch):
    mod = _load()
    fake = {"items": [
        {"name": "xvfb", "kind": "system", "ok": False, "status": "missing"},
        {"name": "nodriver", "kind": "python", "ok": False, "status": "missing"},
        {"name": "scrapper-tool", "kind": "python", "ok": False, "status": "missing"},
        {"name": "patchright-chromium", "kind": "browser", "ok": False, "status": "missing"},
        {"name": "already-there", "kind": "python", "ok": True, "status": "ok"},
    ], "ok": False}
    monkeypatch.setattr(mod, "check", lambda: fake)
    monkeypatch.setattr(mod.platform, "system", lambda: "Linux")
    monkeypatch.setattr(mod.shutil, "which", lambda name: "/usr/bin/apt-get" if name == "apt-get" else None)
    monkeypatch.setattr(mod.os, "geteuid", lambda: 0, raising=False)
    calls = []

    def fake_run(argv, timeout=0):
        calls.append(argv)
        return {"argv": argv, "returncode": 0}

    monkeypatch.setattr(mod, "_run", fake_run)
    mod.install()
    joined = [" ".join(call) for call in calls]
    assert any("apt-get" in c and "install" in c and "xvfb" in c for c in joined)
    assert any("pip install" in c and "nodriver==0.50.99" in c for c in joined)
    assert any("pip install" in c and "scrapper-tool==4.8.0" in c for c in joined)
    assert any("patchright install chromium" in c for c in joined)
    assert not any("already-there" in c for c in joined)
