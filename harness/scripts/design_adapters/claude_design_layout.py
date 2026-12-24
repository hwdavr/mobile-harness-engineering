#!/usr/bin/env python3
"""Extract a state's design layout and picture from a stored Claude Design screen (adapter for `claude-design`).

Usage: claude_design_layout.py --source UX/claude-design/<Name.dc.html> --node <Name> --out <state>.layout.json

Draws the stored copy in Chromium and writes the tool-neutral layout described in
harness/templates/design-layout-template.json, plus `<state>.png` at scale 1. The canvas is never read: every file
must match `manifest.json`, which claude_design_freeze.py writes. The frame ID is the file name without `.dc.html`.

Node IDs come from `data-node`. An element inside a component copy is `<copy>/<id>`, a duplicated element gets `#2`,
and an element without `data-node` is named by its place under the nearest one that has it.

The screen is treated as untrusted: the browser keeps its sandbox, has no network, and is served only files the
manifest lists. Text must use fonts stored in `fonts/`; fonts installed on this computer are refused. Nothing is
written unless the whole screen could be read.

Needs Chromium: set HLS_CHROMIUM to a headless-capable executable, or install Playwright's
(`npx playwright install chromium-headless-shell`).
"""

import argparse
import base64
import fcntl
import json
import os
import re
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
from claude_design_source import (SCREEN_SUFFIX, DesignError, Stored, color_problems, font_faces, palette,  # noqa: E402
                                  sha256, used_files)

ORIGIN = "http://design.invalid"
MEASURE = Path(__file__).with_name("claude_design_measure.js")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".svg": "image/svg+xml", ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}
FLAGS = ["--headless", "--remote-debugging-pipe", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
         "--force-color-profile=srgb", "--font-render-hinting=none", "--disable-background-networking",
         "--host-resolver-rules=MAP * ~NOTFOUND", "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
         "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]


def find_browser():
    chosen = os.environ.get("HLS_CHROMIUM")
    if chosen:
        if not os.access(chosen, os.X_OK):
            raise DesignError(f"HLS_CHROMIUM is not an executable: {chosen}")
        return chosen
    found = []
    for cache in ("Library/Caches/ms-playwright", ".cache/ms-playwright"):
        for path in (Path.home() / cache).glob("chromium_headless_shell-*/*/*headless[_-]shell"):
            found.append((int(re.search(r"shell-(\d+)", path.as_posix())[1]), str(path)))
    if not found:
        raise DesignError("no Chromium found; set HLS_CHROMIUM or run `npx playwright install chromium-headless-shell`")
    return max(found)[1]


class Browser:
    """Chromium over its debugging pipe: no open port, no extra packages. `serve(url)` answers every request."""

    def __init__(self, executable, serve, timeout):
        self.serve, self.deadline, self.count, self.buffer, self.session = serve, time.monotonic() + timeout, 0, b"", None
        self.profile = tempfile.TemporaryDirectory(prefix="claude-design-", ignore_cleanup_errors=True)
        read_command, self.out = os.pipe()
        self.inp, write_result = os.pipe()
        # Chromium reads commands on descriptor 3 and answers on 4.
        ends = [fcntl.fcntl(end, fcntl.F_DUPFD, 10) for end in (read_command, write_result)]
        launch = ("import os, sys; os.dup2(int(sys.argv[1]), 3); os.dup2(int(sys.argv[2]), 4); "
                  "os.execv(sys.argv[3], sys.argv[3:])")
        self.errors = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            [sys.executable, "-I", "-c", launch, str(ends[0]), str(ends[1]), executable, *FLAGS,
             f"--user-data-dir={self.profile.name}", "about:blank"],
            pass_fds=ends, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=self.errors)
        for end in (read_command, write_result, *ends):
            os.close(end)

    def close(self):
        self.process.kill()
        self.process.wait()
        for end in (self.inp, self.out):
            os.close(end)
        self.errors.close()
        self.profile.cleanup()

    def send(self, method, params=None):
        self.count += 1
        message = {"id": self.count, "method": method, "params": params or {}}
        if self.session:
            message["sessionId"] = self.session
        data = json.dumps(message).encode() + b"\0"
        try:
            while data:
                data = data[os.write(self.out, data):]
        except OSError:
            self.stopped()
        return self.count

    def stopped(self):
        self.process.wait()
        self.errors.seek(0)
        lines = self.errors.read().decode(errors="replace").strip().splitlines()
        raise DesignError("Chromium stopped before the screen was read"
                          + (f": {lines[-1][:200]}" if lines else "") + " (it cannot start inside an agent sandbox)")

    def receive(self):
        while b"\0" not in self.buffer:
            left = self.deadline - time.monotonic()
            if left <= 0 or not select.select([self.inp], [], [], left)[0]:
                raise DesignError("timed out while drawing the screen")
            chunk = os.read(self.inp, 1 << 20)
            if not chunk:
                self.stopped()
            self.buffer += chunk
        message, self.buffer = self.buffer.split(b"\0", 1)
        return json.loads(message)

    def call(self, method, params=None, until=None):
        """Send a command and answer page requests until its result (and the event `until`) arrives."""
        number, result, seen = self.send(method, params), None, until is None
        while result is None or not seen:
            message = self.receive()
            if message.get("id") == number:
                if "error" in message:
                    raise DesignError(f"Chromium refused {method}: {message['error'].get('message')}")
                result = message["result"]
            elif message.get("method") == "Fetch.requestPaused":
                self.answer(message["params"])
            elif message.get("method") == until:
                seen = True
        return result

    def answer(self, request):
        served = self.serve(request["request"]["url"])
        if served is None:
            self.send("Fetch.failRequest", {"requestId": request["requestId"], "errorReason": "BlockedByClient"})
            return
        body, kind = served
        self.send("Fetch.fulfillRequest", {
            "requestId": request["requestId"], "responseCode": 200, "body": base64.b64encode(body).decode(),
            "responseHeaders": [{"name": "Content-Type", "value": kind}, {"name": "Access-Control-Allow-Origin", "value": "*"}]})


class Folder(Stored):
    """The stored files are the only thing the page can load."""

    def __init__(self, root):
        super().__init__(root)
        self.served, self.refused, self.faces = {}, [], ""

    def serve(self, url):
        parts = urlsplit(url)
        path = unquote(parts.path).removeprefix("/")
        if parts.netloc == "fonts.googleapis.com":
            return self.faces.encode(), TYPES[".css"]
        if path == "favicon.ico" or path.startswith("__missing-font/"):
            return None
        if f"{parts.scheme}://{parts.netloc}" != ORIGIN:
            self.refused.append(url[:120])
            return None
        try:
            data = self.read(path)
        except DesignError as error:
            self.refused.append(str(error))
            return None
        self.served[path] = sha256(data)
        kind = TYPES.get(Path(path).suffix.lower())
        if not kind:
            kind = ("image/png" if data.startswith(b"\x89PNG") else "image/jpeg" if data.startswith(b"\xff\xd8")
                    else "image/webp" if data[8:12] == b"WEBP" else "image/gif" if data.startswith(b"GIF8")
                    else "image/svg+xml" if b"<svg" in data[:512] else "application/octet-stream")
        return data, kind


def draw(source, timeout=60):
    """Return (nodes, png, dependencies, browser version) for a stored screen."""
    folder, screen = Folder(source.parent), source.name.removesuffix(SCREEN_SUFFIX)
    scans = used_files(source.name, folder.read)
    preview = scans[source.name].preview or {}
    size = (preview.get("width"), preview.get("height"))
    if not all(isinstance(side, int) and 40 <= side <= 8000 for side in size):
        raise DesignError(f"{source.name} needs a $preview width and height")
    folder.faces = font_faces([font for item in scans.values() if item for font in item.fonts],
                              folder.manifest["fonts"], ORIGIN)
    imports = {name: item.imports for name, item in scans.items() if item}

    browser = Browser(find_browser(), folder.serve, timeout)
    try:
        target = browser.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        browser.session = browser.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        version = browser.call("Browser.getVersion")["product"]
        for method in ("Page.enable", "DOM.enable", "CSS.enable"):
            browser.call(method)
        browser.call("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
        browser.call("Emulation.setDeviceMetricsOverride",
                     {"width": size[0], "height": size[1], "deviceScaleFactor": 1, "mobile": False})
        browser.call("Page.navigate", {"url": f"{ORIGIN}/{source.name}"}, until="Page.loadEventFired")
        config = json.dumps({"screen": screen, "imports": imports})
        answer = browser.call("Runtime.evaluate", {"expression": f"({MEASURE.read_text(encoding='utf-8').strip()})({config})",
                                                   "awaitPromise": True, "returnByValue": True})
        result = answer["result"].get("value") or {"error": str(answer.get("exceptionDetails"))[:300]}
        if folder.refused:
            raise DesignError(f"{source.name} tried to load something that is not stored: {folder.refused[0]}")
        if "error" in result:
            raise DesignError(f"{source.name}: {result['error']}")
        frame = result["nodes"][0]
        if (frame["width"], frame["height"]) != size:
            raise DesignError(f"{source.name} is {frame['width']}x{frame['height']}, but its $preview is {size[0]}x{size[1]}")
        check_fonts(browser, source.name)
        png = base64.b64decode(browser.call("Page.captureScreenshot", {
            "format": "png", "clip": {"x": 0, "y": 0, "width": size[0], "height": size[1], "scale": 1}})["data"])
    finally:
        browser.close()
    dependencies = [{"path": path, "sha256": digest} for path, digest in sorted(folder.served.items()) if path != source.name]
    return result["nodes"], png, dependencies, version


def check_fonts(browser, name):
    """Every letter must come from a stored font: a fallback would measure differently on another computer."""
    root = browser.call("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    for node in browser.call("DOM.querySelectorAll", {"nodeId": root, "selector": "[data-font-probe]"})["nodeIds"]:
        for font in browser.call("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]:
            if not font["isCustomFont"]:
                markup = browser.call("DOM.getOuterHTML", {"nodeId": node})["outerHTML"]
                words = " ".join(re.sub(r"<[^>]*>", " ", markup).split())[:60]
                raise DesignError(f"{name}: \"{words}\" uses {font['familyName']} from this computer; "
                                  "store the font it needs with claude_design_freeze.py --font")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--node", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        if not args.source.name.endswith(SCREEN_SUFFIX) or not args.source.is_file():
            raise DesignError(f"source must be an existing {SCREEN_SUFFIX} file: {args.source}")
        if not args.out.name.endswith(".layout.json"):
            raise DesignError("--out must end in .layout.json")
        if args.node != args.source.name.removesuffix(SCREEN_SUFFIX):
            raise DesignError(f"node {args.node} is not this screen; its ID is {args.source.name.removesuffix(SCREEN_SUFFIX)}")
        nodes, png, dependencies, version = draw(args.source)
        rules = args.source.resolve().parent.parent / "design-system/visual-rules.md"
        problems = color_problems(used_files(args.source.name, Stored(args.source.parent).read),
                                  palette(rules) if rules.is_file() else set())
    except DesignError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
    frame = nodes[0]
    layout = {
        "version": 1,
        "tool": "claude-design",
        "source": args.source.as_posix(),
        "source_sha256": sha256(args.source.read_bytes()),
        "dependencies": dependencies,
        "renderer": version,
        "frame": {"id": frame["id"], "name": frame["name"], "width": frame["width"], "height": frame["height"]},
        "nodes": nodes,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    outputs = {args.out: (json.dumps(layout, indent=2, ensure_ascii=False) + "\n").encode(),
               args.out.with_name(args.out.name.removesuffix(".layout.json") + ".png"): png}
    for path, data in outputs.items():
        path.with_name(f".{path.name}.partial").write_bytes(data)
    for path in outputs:
        os.replace(path.with_name(f".{path.name}.partial"), path)
    for file, color, problem in problems:
        print(f"WARNING: {file}: {color}: {problem} (check-ui-contract.py rejects it before approval)")
    print(f"PASS: wrote {args.out} and its PNG ({len(nodes)} nodes, frame {frame['id']} {frame['width']}x{frame['height']})")


if __name__ == "__main__":
    main()
