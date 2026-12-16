"""Small Node probes used by workspace localization and studio UI tests.

The probes load the real browser modules with a minimal DOM stub so translated output and pure UI helpers are
verified by executing the shipped code instead of matching strings. Node is optional: callers skip the test when
no runtime is available.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def node_binary():
    candidates = [
        os.environ.get("NEXUS_NODE_BIN"),
        shutil.which("node"),
        shutil.which("nodejs"),
        "/workspace/tmp/node-v22.14.0-linux-x64/bin/node",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def _scratch_dir():
    for candidate in (os.environ.get("NEXUS_TEST_TMP"), "/workspace/.tmp"):
        if candidate and Path(candidate).is_dir():
            return candidate
    return None


def run_node(script, args=(), stdin=""):
    """Runs a probe script and returns stdout. Returns None when no Node runtime is installed."""
    node = node_binary()
    if not node:
        return None
    with tempfile.TemporaryDirectory(dir=_scratch_dir()) as tmp:
        probe = Path(tmp) / "probe.js"
        probe.write_text(script, encoding="utf-8")
        completed = subprocess.run(
            [node, str(probe), *[str(arg) for arg in args]],
            input=stdin,
            capture_output=True,
            text=True,
            timeout=180,
        )
    if completed.returncode != 0:
        raise AssertionError(f"node probe failed: {completed.stderr.strip()[:2000]}")
    return completed.stdout


DOM_STUB = """
global.Node = { TEXT_NODE: 3, ELEMENT_NODE: 1 };
global.NodeFilter = { SHOW_TEXT: 4 };
global.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } };
global.MutationObserver = class { observe() {} disconnect() {} };
const elementStub = () => ({
  nodeType: 1, tagName: 'DIV', lang: '', matches: () => false,
  querySelectorAll: () => [], querySelector: () => null,
  getAttribute: () => null, setAttribute: () => {},
  closest: () => null, addEventListener: () => {}, dispatchEvent: () => {},
  classList: { add() {}, remove() {} },
});
global.document = {
  documentElement: { lang: '' }, body: elementStub(),
  addEventListener: () => {}, querySelectorAll: () => [], querySelector: () => null,
  dispatchEvent: () => {}, createElement: () => elementStub(),
  createTreeWalker: () => ({ nextNode: () => null }),
};
global.window = global;
"""

I18N_PROBE = DOM_STUB + """
const fs = require('fs');
const source = fs.readFileSync(process.argv[2], 'utf8');
new Function('window', 'document', 'Node', 'NodeFilter', 'MutationObserver', 'CustomEvent', source)(
  global.window, global.document, global.Node, global.NodeFilter, global.MutationObserver, global.CustomEvent
);
const i18n = global.NEXUS_I18N;
if (!i18n) { console.error('NEXUS_I18N missing'); process.exit(2); }
const locale = process.argv[3];
if (locale) i18n.setLocale(locale);
const lines = fs.readFileSync(0, 'utf8').split('\\n').filter(line => line.length);
process.stdout.write(JSON.stringify(lines.map(line => i18n.translate(line))));
"""


def translate_all(strings, locale, module_path=None):
    """Translates strings with the shipped frontend/i18n.js in the requested locale."""
    path = module_path or (ROOT / "frontend" / "i18n.js")
    payload = "\n".join(strings) + "\n"
    output = run_node(I18N_PROBE, args=[str(path), locale], stdin=payload)
    if output is None:
        return None
    return json.loads(output)
