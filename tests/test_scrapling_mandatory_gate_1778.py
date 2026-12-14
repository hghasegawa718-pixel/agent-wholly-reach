import argparse, json, pathlib, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import importlib.util
ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location('gate1778', _paths.find_script(ROOT, "scripts/research_scrapling_gate.py"))
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)
ALL_METHODS, POLICY_SKIPPED, run_gate = gate.ALL_METHODS, gate.POLICY_SKIPPED, gate.run_gate

HTML = b"""<!doctype html><html><head><title>gate fixture</title></head><body>
<div class="comment" id="c1">first comment</div><div class="comment">second comment</div>
</body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(HTML)))
        self.end_headers()
        self.wfile.write(HTML)

    def log_message(self, *args):
        pass


def test_mandatory_gate_covers_all_methods_with_local_fixture(tmp_path):
    # Scrapling is an optional runtime (separate venv + browser), not a hard package
    # dependency. If it is unavailable in this interpreter, skip rather than fail:
    # a missing optional tool is not a product defect.
    import importlib.util as _ilu
    if _ilu.find_spec("scrapling") is None:
        import pytest as _pytest
        _pytest.skip("scrapling runtime not installed in this interpreter")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    html_file = tmp_path / "fixture.html"
    html_file.write_bytes(HTML)
    out = tmp_path / "gate"
    args = argparse.Namespace(
        item="local-fixture", url=f"http://127.0.0.1:{server.server_port}/",
        output_dir=str(out), selector=".comment", pattern="comment",
        proxy=None, executable_path=None, offline_fixture=str(html_file),
        skip_browser=True, timeout=10)
    try:
        result = run_gate(args)
    finally:
        server.shutdown()
        server.server_close()
    assert result["gate_passed"], result["missing"]
    assert result["methods"] == len(ALL_METHODS) == 26
    manifest = json.loads((out / "scrapling-gate-manifest.json").read_text(encoding="utf-8"))
    for method in ALL_METHODS:
        suffix = method.split(".", 1)[1]
        assert any(key.split(".", 1)[1] == suffix and val in {
            "attempted", "error", "not_applicable", "policy_skipped"}
            for key, val in manifest["statuses"].items()), method
    assert manifest["policy"]["no_cookie_token_profile_read"] is True
    for name, reason in POLICY_SKIPPED.items():
        row = manifest["statuses"]["mcp." + name]
        assert row == "policy_skipped"
    assert (out / "scrapling-gate-manifest.json").stat().st_size > 1000
    assert all(row["sha256"] for row in manifest["saved_files"])
