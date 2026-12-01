"""Check the 1.6.156 anonymous candidate boundary receipts."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/anonymous-boundaries-1.6.156"


def read_json(name):
    path = ASSETS / name
    return path, json.loads(path.read_text(encoding="utf-8")), hashlib.sha256(path.read_bytes()).hexdigest()


def test_boundary_index_matches_receipts():
    _, index, _ = read_json("boundary-index.json")
    assert index["version"] == "1.6.156"
    assert index["complete"] is False
    names = {row["name"] for row in index["files"]}
    assert "boundary-index.json" not in names
    assert len(names) == 5
    for row in index["files"]:
        path = ASSETS / row["name"]
        assert path.is_file()
        assert path.stat().st_size == row["bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]


def test_reddit_tool_and_json_shell_boundaries():
    path, data, digest = read_json("reddit-scraper-boundary.json")
    assert digest == "c382d8630f6f0b297d03a1286c7da3bfcb13e52b559776214a403983a8687d41"
    assert data["complete"] is False
    assert data["conditions"]["cookies_or_tokens_read"] is False
    checks = {row["name"]: row for row in data["checks"]}
    assert checks["about_python"]["exit_code"] == 0
    assert checks["post_askreddit"]["exit_code"] == 1
    assert checks["subreddit_python"]["exit_code"] == 1
    assert checks["post_askreddit"]["output_file_created"] is False

    path, data, digest = read_json("reddit-old-json-boundary.json")
    assert digest == "e7774be4e1ed9b7dc2ad418af2ab7f4367d2fe364eb3cb34be54234f259ab2b8"
    assert data["complete"] is False
    assert "html login/register shell" in data["finding"].lower()
    assert len(data["repeat"]) == 3
    assert len({row["sha256"] for row in data["repeat"]}) == 3


def test_bilibili_and_tool_candidate_boundaries():
    path, data, digest = read_json("bilibili-dynamic-four-modes-boundary.json")
    assert digest == "6538f414308a002fcc8e00931729995e055cfc8e47aaa3eaa1391879c2e92327"
    assert data["result"]["unique_nodes"] == 1783
    assert data["target"]["hint"] == 2125
    assert data["result"]["complete"] is False
    assert data["conditions"]["cookies_or_tokens_read"] is False

    path, data, digest = read_json("tool-candidates-boundary.json")
    assert digest == "7718a70db6183bdd8480bf8429ff0cbaa8454f5e5216061f528b032e8d157ddc"
    assert data["complete"] is False
    results = {row["name"]: row["result"] for row in data["claims"]}
    assert results["ks-harvest"] == "licensed_only"
    assert results["kuaishou-comment-scraper"] == "login_or_captcha_dependent"
    assert len(data["repositories"]) == 4


def test_openmediacrawl_auth_boundary():
    path, data, digest = read_json("openmediacrawl-auth-boundary.json")
    assert digest == "474902e565e5d0bfbeab1d2aab718cb3e5745599dff9842aadd755124cd045c6"
    assert data["complete"] is False
    assert data["conditions"]["no_user_cookie_import"] is True
    commands = data["commands"]
    assert commands[0]["result"].startswith("logged_in=false")
    assert "AUTH_REQUIRED" in commands[1]["result"]
    assert len(data["source_files"]) == 10


