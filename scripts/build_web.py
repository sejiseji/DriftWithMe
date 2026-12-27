from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import pyxel

APP_NAME = "drift-with-me-web"
FIXED_ZIP_DATE = (1980, 1, 1, 0, 0, 0)
DEFAULT_OUTPUTS = ("index.html", "docs/index.html", "web/index.html")
DISABLED_GAMEPAD = 'gamepad: "disabled"'
WEB_HASH_LENGTH = 12
BUILD_INFO_RELATIVE_PATH = Path("src") / "drift_with_me" / "build_info.py"
WATER_STUDY_ASSET_RELATIVE_PATH = Path("drift_with_me/assets/water_study")
WATER_STUDY_RUNTIME_PACK = "approved_look04_plus_sparkle"
WATER_STUDY_RUNTIME_LAYER_PREFIXES = (
    "water_deep_plane_e_",
    "water_mid_plane_e_",
    "water_surface_plane_e_",
    "water_surface_caustics_plane_e_",
    "water_highlights_plane_e_",
)


HOST_CSS = """:root {
  --drift-visible-width: 100vw;
  --drift-visible-height: 100svh;
  color-scheme: dark;
}

html,
body {
  margin: 0;
  width: var(--drift-visible-width);
  height: var(--drift-visible-height);
  overflow: hidden;
  background: #071016;
  overscroll-behavior: none;
}

body {
  position: fixed;
  inset: 0;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}

#orientation-message {
  display: none;
  position: fixed;
  top: max(10px, env(safe-area-inset-top));
  left: max(12px, env(safe-area-inset-left));
  right: max(12px, env(safe-area-inset-right));
  z-index: 10;
  padding: 8px 10px;
  box-sizing: border-box;
  border: 1px solid rgba(243, 241, 223, 0.35);
  border-radius: 8px;
  background: rgba(7, 16, 22, 0.88);
  color: #f3f1df;
  font: 600 13px/1.35 system-ui, sans-serif;
  text-align: center;
  pointer-events: none;
}

body.drift-portrait #orientation-message {
  display: block;
}

@media (hover: none), (pointer: coarse) {
  html,
  body,
  canvas {
    cursor: none;
  }
}
"""


HOST_JS = """(() => {
  if (window === window.top) {
    const frame = document.createElement("iframe");
    frame.src = window.location.href;
    frame.title = "DriftWithMe";
    frame.style.cssText = "border:0;position:absolute;left:0;top:0;transform-origin:top left";
    const fitFrame = () => {
      const viewport = window.visualViewport;
      const width = viewport ? viewport.width : window.innerWidth;
      const height = viewport ? viewport.height : window.innerHeight;
      const logical = window.__driftWithMeLogicalSize;
      const scale = Math.min(1, width / logical.width, height / logical.height);
      frame.style.width = `${Math.ceil(width / scale)}px`;
      frame.style.height = `${Math.ceil(height / scale)}px`;
      frame.style.transform = `scale(${scale})`;
    };
    // Diagnosis is owned by the parent DOM, independent of game hit tests/draws.
    const traceEnabled = (() => {
      try { return new window.URLSearchParams(window.location.search).get("trace") === "ui"; }
      catch { return false; }
    })();
    if (traceEnabled) {
      let panel = null, frozenText = "", liveText = "";
      const compact = (value) => {
        try { return JSON.stringify(value ?? null, (_key, v) =>
          typeof v === "number" && Number.isFinite(v) ? Math.round(v * 100) / 100 : v
        ).slice(0, 110); } catch { return "?"; }
      };
      const render = () => {
        if (!frozenText) return;
        if (!panel) {
          panel = document.createElement("pre");
          panel.id = "drift-ui-diagnostic";
          panel.setAttribute("role", "status");
          panel.style.cssText = "position:fixed;z-index:2147483647;inset:0;margin:0;"
            + "padding:6px;box-sizing:border-box;background:#080a10;color:#f4f4df;"
            + "font:clamp(10px,1.65vw,14px)/1.12 monospace;white-space:pre-wrap;"
            + "overflow:auto;overflow-wrap:anywhere;pointer-events:auto";
          document.body.appendChild(panel);
        }
        panel.textContent = frozenText + "\\nLIVE JS " + liveText;
      };
      const format = (f) => {
        const state = f.state || {}, input = f.input || {}, host = f.host || {};
        const boundary = input.boundary || {}, received = boundary.received || {};
        const types = boundary.types || {};
        const native = state.native_buttons || f.native_buttons || {};
        const contract = input.contract || f.inputcontract || state.input_contract || {};
        const taps = (host.attempts || host.taps || []).slice(-3);
        const geometry = host.geometry || {};
        const box = (r) => r ? [r.left,r.top,r.width,r.height] : null;
        const vp = (r) => r ? [r.width,r.height,r.offsetLeft,r.offsetTop,r.scale] : null;
        return [
          "INPUT TRACE / SCREENSHOT / RAM ONLY",
          "BUILD " + f.build + " WHY " + f.reason + " BOOT " + f.boot,
          "SOURCE " + input.source + " ERR " + input.reason
            + " SEQ " + input.sequence + "/" + input.seen_before,
          "SELECTED down/press/release "
            + compact([input.down,input.pressed,input.released ?? contract.released])
            + " HOST " + compact([host.pointer?.down,host.pointer?.pressed,host.pointer?.released]),
          "NATIVE held/press " + compact([native.down,native.pressed])
            + " SOURCEGEN " + contract.generation + " CANCELLED " + contract.cancelled,
          "HOST seq/downxy/currentxy/active " + compact([host.pointer?.sequence,
            host.pointer?.pressedX,host.pointer?.pressedY,host.pointer?.x,host.pointer?.y,
            host.pointer?.activePointerId]),
          "RAW seq/epoch " + compact([received.sequence,received.epoch])
            + " C" + compact(received.current) + " P" + compact(received.press),
          "TYPES C/P/seq/flags " + compact([types.current,types.press,
            types.sequence,types.flags]),
          "PY converted " + compact(boundary.converted) + " FINAL " + compact(boundary.final)
            + " " + boundary.decision,
          "XY selected " + compact(input.point)
            + " native " + compact(input.native || state.native),
          "SCREEN " + state.screen + " WEEK " + compact(state.week)
            + " CASE " + state.case + " Q " + state.question,
          "PAGE " + state.page + "/" + state.pages + " TEXT " + state.chars + "/" + state.total,
          "WAIT draw/release/menu/week/field " + compact(Object.values(state.gates || {}))
            + " LIFE " + compact(state.life),
          ...taps.map((t,i) => "T" + (i+1) + " " + t.reason + " S" + t.sequence
            + " C" + compact(t.client) + " L" + compact(t.down || t.logical)
            + " held " + t.held + " epoch " + t.epoch),
          "CANVAS xywh " + compact(box(geometry.canvas)) + " BUF " + compact(geometry.backing),
          "VIEW wh/offset/scale C " + compact(vp(geometry.childViewport))
            + " P " + compact(vp(geometry.parentViewport)),
          "FRAME xywh " + compact(box(geometry.iframeRect))
            + " " + compact(geometry.iframeTransform),
          "FROZEN: screenshot now; taps blocked. Reload without trace to resume."
        ].join("\\n");
      };
      window.addEventListener("message", (event) => {
        if (event.source !== frame.contentWindow || event.origin !== window.location.origin) return;
        const data = event.data;
        if (!data || data.channel !== "drift-ui-trace-v2" || typeof data.payload !== "string"
            || data.payload.length > 65536) return;
        try {
          const value = JSON.parse(data.payload);
          if (!value || typeof value !== "object" || Array.isArray(value)) return;
          if (data.kind === "freeze" && typeof value.reason === "string") {
            if (!frozenText) frozenText = format(value);
          }
          else if (data.kind === "live") liveText = compact(value);
          else return;
          render();
        } catch { /* Malformed diagnostic data never changes the game. */ }
      });
    }
    fitFrame();document.body.appendChild(frame);
    window.addEventListener("resize", fitFrame);
    window.visualViewport?.addEventListener("resize", fitFrame);
    return;
  }
  const root = document.documentElement;
  const body = document.body;
  const pointer = {
    down: false,
    pressed: false,
    released: false,
    x: 0,
    y: 0,
    inside: false,
    sequence: 0,
    pressedX: 0,
    pressedY: 0,
    pressedSequence: 0,
    pressedEpoch: 0,
    cancelled: false,
  };
  window.__driftWithMePointer = pointer;
  let activePointerId = null;

  const updateViewport = () => {
    const viewport = window.visualViewport;
    const width = viewport ? viewport.width : window.innerWidth;
    const height = viewport ? viewport.height : window.innerHeight;
    root.style.setProperty("--drift-visible-width", `${Math.floor(width)}px`);
    root.style.setProperty("--drift-visible-height", `${Math.floor(height)}px`);
    body.classList.toggle("drift-portrait", height > width);
  };

  const findCanvas = () => document.querySelector("canvas");

  const logicalSize = () => {
    const configured = window.__driftWithMeLogicalSize || {};
    const canvas = findCanvas();
    return {
      width: Number(configured.width) || (canvas ? canvas.width : 512),
      height: Number(configured.height) || (canvas ? canvas.height : 236),
    };
  };

  // One synchronous primitive-only read, independent of diagnosis and Python proxies.
  window.__driftWithMeReadPointerSnapshot = () => {
    const configured = window.__driftWithMeLogicalSize || {};
    return JSON.stringify({
      schema: 1, sequence: pointer.sequence,
      down: pointer.down, pressed: pointer.pressed, released: pointer.released,
      cancelled: pointer.cancelled, inside: pointer.inside,
      current: {x: pointer.x, y: pointer.y},
      press: {x: pointer.pressedX, y: pointer.pressedY,
        sequence: pointer.pressedSequence, epoch: pointer.pressedEpoch},
      logical: {width: configured.width || 512, height: configured.height || 236},
      epoch: window.__driftWithMeLifecycle?.inputEpoch ?? 0,
    });
  };

  const eventToLogical = (event) => {
    const canvas = findCanvas();
    const size = logicalSize();
    if (!canvas) {
      return { x: pointer.x, y: pointer.y, inside: false };
    }
    const rect = canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      return { x: pointer.x, y: pointer.y, inside: false };
    }
    // Pyxel preserves the game aspect ratio inside the canvas backing buffer.
    // Exclude that letterbox before converting CSS/client coordinates to game pixels.
    const bufferWidth = canvas.width;
    const bufferHeight = canvas.height;
    if (bufferWidth <= 0 || bufferHeight <= 0) {
      return { x: pointer.x, y: pointer.y, inside: false };
    }
    const scale = Math.min(bufferWidth / size.width, bufferHeight / size.height);
    const contentWidth = size.width * scale;
    const contentHeight = size.height * scale;
    const bufferX = ((event.clientX - rect.left) * bufferWidth) / rect.width;
    const bufferY = ((event.clientY - rect.top) * bufferHeight) / rect.height;
    const rawX = (bufferX - (bufferWidth - contentWidth) / 2) / scale;
    const rawY = (bufferY - (bufferHeight - contentHeight) / 2) / scale;
    const inside = rawX >= 0 && rawX <= size.width && rawY >= 0 && rawY <= size.height;
    return {
      x: Math.max(0, Math.min(size.width - 1, rawX)),
      y: Math.max(0, Math.min(size.height - 1, rawY)),
      inside,
    };
  };

  // Optional, memory-only evidence. Never changes input ownership or captures.
  const uiTrace = (() => {
    try {
      if (typeof window.URLSearchParams !== "function" ||
          new window.URLSearchParams(window.location?.search || "").get("trace") !== "ui") {
        return null;
      }
    } catch { return null; }
    const events = [], taps = [], attempts = [];
    let bootCount = 0, geometry = null;
    const viewport = (win) => {
      const v = win.visualViewport;
      return { width: v?.width ?? win.innerWidth ?? null,
        height: v?.height ?? win.innerHeight ?? null,
        offsetLeft: v?.offsetLeft ?? null, offsetTop: v?.offsetTop ?? null,
        scale: v?.scale ?? null };
    };
    const rectValue = (r) => r ? { left: r.left, top: r.top,
      width: r.width, height: r.height } : null;
    const snapshot = () => {
      const g = { canvas: null, backing: null, logical: logicalSize(),
        childViewport: null, parentViewport: null, iframeRect: null, iframeTransform: null };
      try {
        const c = findCanvas();
        if (c) { g.canvas = rectValue(c.getBoundingClientRect());
          g.backing = { width: c.width, height: c.height }; }
      } catch { /* A missing canvas must not affect a trace-enabled game. */ }
      try { g.childViewport = viewport(window); } catch { /* Read-only evidence. */ }
      try {
        g.parentViewport = viewport(window.parent);
        const f = window.frameElement;
        if (f) { g.iframeRect = rectValue(f.getBoundingClientRect());
          g.iframeTransform = f.style?.transform ?? null; }
      } catch { /* Parent may not be same-origin. */ }
      return g;
    };
    const record = (kind, event, reason, position) => {
      try {
        geometry = snapshot();
        const contact = event?.changedTouches?.[0] || event;
        const entry = { kind, reason, time: window.performance?.now?.() ?? Date.now(),
          sequence: pointer.sequence, seq: pointer.sequence,
          pointerId: event?.pointerId ?? contact?.identifier ?? null,
          pointerType: event?.pointerType ?? null, type: event?.type ?? null,
          isTrusted: event?.isTrusted ?? null,
          client: [contact?.clientX ?? null, contact?.clientY ?? null],
          down: [pointer.pressedX, pointer.pressedY], current: [pointer.x, pointer.y],
          logical: position ? [position.x, position.y] : null,
          held: pointer.down, epoch: window.__driftWithMeLifecycle?.inputEpoch ?? null };
        if (kind === "pd") entry.geometry = geometry;
        events.push(entry); if (events.length > 32) events.shift();
        send("live", JSON.stringify({kind,reason,sequence:pointer.sequence,
          down:pointer.down,pressed:pointer.pressed,released:pointer.released,
          activePointerId,epoch:window.__driftWithMeLifecycle?.inputEpoch ?? null}));
        if (kind === "pd") {
          attempts.push(entry); if (attempts.length > 3) attempts.shift();
        }
        if (kind === "pd" && reason === "accepted") {
          taps.push(entry); if (taps.length > 3) taps.shift();
        }
      } catch { /* Diagnostics must not change game behavior. */ }
    };
    try { geometry = snapshot(); } catch { /* Read-only evidence. */ }
    const send = (kind, payload) => {
      try {
        if (typeof payload !== "string" || payload.length > 65536) return false;
        window.parent.postMessage(
          {channel:"drift-ui-trace-v2",kind,payload}, window.location.origin);
        return true;
      } catch { return false; }
    };
    const api = { enabled: true,
      publish: (payload) => send("freeze", payload),
      read: () => JSON.stringify({ events, taps, attempts, geometry, boot: bootCount,
        pointer: {...pointer, activePointerId} }),
      boot: () => ++bootCount };
    window.__driftWithMeUiTrace = api;
    return { record };
  })();

  const preventCanvasGesture = (event) => {
    if (event.cancelable) {
      event.preventDefault();
    }
  };

  const capturePointer = (pointerId) => {
    const canvas = findCanvas();
    if (!canvas || !canvas.setPointerCapture) {
      return;
    }
    try {
      canvas.setPointerCapture(pointerId);
    } catch {
      // The browser may already have released capture during fast orientation changes.
    }
  };

  const releasePointer = (pointerId) => {
    const canvas = findCanvas();
    if (!canvas || !canvas.releasePointerCapture) {
      return;
    }
    try {
      canvas.releasePointerCapture(pointerId);
    } catch {
      // Ignore stale pointer ids.
    }
  };

  const onPointerDown = (event) => {
    if (window.__driftWithMeLifecycle?.active === false) {
      uiTrace?.record("pd", event, "inactive");
      return;
    }
    const position = eventToLogical(event);
    if (!position.inside || activePointerId !== null) {
      uiTrace?.record("pd", event, !position.inside ? "outside" : "active-pointer", position);
      return;
    }
    activePointerId = event.pointerId;
    capturePointer(event.pointerId);
    pointer.down = true;
    pointer.pressed = true;
    pointer.released = false;
    pointer.x = position.x;
    pointer.y = position.y;
    pointer.inside = true;
    pointer.pressedX = position.x;
    pointer.pressedY = position.y;
    pointer.sequence += 1;
    pointer.pressedSequence = pointer.sequence;
    pointer.pressedEpoch = window.__driftWithMeLifecycle?.inputEpoch ?? 0;
    pointer.cancelled = false;
    preventCanvasGesture(event);
    uiTrace?.record("pd", event, "accepted", position);
  };

  const onPointerMove = (event) => {
    if (activePointerId !== event.pointerId) {
      return;
    }
    const position = eventToLogical(event);
    pointer.down = true;
    pointer.x = position.x;
    pointer.y = position.y;
    pointer.inside = position.inside;
    preventCanvasGesture(event);
  };

  const onPointerFinish = (event) => {
    if (activePointerId !== event.pointerId) {
      uiTrace?.record(event.type === "pointercancel" ? "cancel" : "pu", event, "inactive-pointer");
      return;
    }
    const position = eventToLogical(event);
    pointer.down = false;
    // Keep a short tap pending until Python consumes its sequence.
    // Cancellation must never turn into a UI activation.
    if (event.type === "pointercancel") {
      pointer.pressed = false;
      pointer.cancelled = true;
    }
    pointer.released = true;
    pointer.x = position.x;
    pointer.y = position.y;
    pointer.inside = position.inside;
    activePointerId = null;
    releasePointer(event.pointerId);
    preventCanvasGesture(event);
    uiTrace?.record(event.type === "pointercancel" ? "cancel" : "pu", event, "accepted", position);
  };

  const cancelPointer = () => {
    activePointerId = null;
    pointer.down = false;
    pointer.pressed = false;
    pointer.released = true;
    pointer.inside = false;
    pointer.cancelled = true;
  };

  const invalidatePointerGeometry = (event) => {
    updateViewport();
    cancelPointer();
    // Python must also discard the old logical anchor and wait for release.
    const lifecycle = window.__driftWithMeLifecycle;
    if (lifecycle) lifecycle.inputEpoch += 1;
    uiTrace?.record("geometry", event, "invalidated");
  };
  updateViewport();
  window.addEventListener("resize", invalidatePointerGeometry, { passive: true });
  window.addEventListener("orientationchange", invalidatePointerGeometry, { passive: true });
  window.addEventListener("blur", cancelPointer, { passive: true });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelPointer();
    }
  }, { passive: true });
  if (uiTrace) {
    for (const name of ["mousedown", "touchstart", "touchend"]) {
      document.addEventListener(name, (event) => uiTrace.record("observer", event, "passive"),
        { passive: true });
    }
  }
  document.addEventListener("contextmenu", (event) => event.preventDefault());
  document.addEventListener("pointerdown", onPointerDown, { passive: false });
  document.addEventListener("pointermove", onPointerMove, { passive: false });
  document.addEventListener("pointerup", onPointerFinish, { passive: false });
  document.addEventListener("pointercancel", onPointerFinish, { passive: false });

  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", invalidatePointerGeometry, { passive: true });
    window.visualViewport.addEventListener("scroll", invalidatePointerGeometry, { passive: true });
  }
})();
"""


def runtime_copy_ignored_names(source_root: Path, directory: Path, names: list[str]) -> set[str]:
    ignored = {name for name in names if name == "__pycache__" or name.endswith(".egg-info")}
    relative = directory.resolve().relative_to(source_root.resolve())
    approved_root = WATER_STUDY_ASSET_RELATIVE_PATH / WATER_STUDY_RUNTIME_PACK
    if relative == WATER_STUDY_ASSET_RELATIVE_PATH:
        ignored.update(name for name in names if name != WATER_STUDY_RUNTIME_PACK)
    elif relative == approved_root:
        allowed = {"production_manifest.json", "data", "chunks_256"}
        ignored.update(name for name in names if name not in allowed)
    elif relative == approved_root / "data":
        ignored.update(name for name in names if name != "binding_manifest.json")
    elif relative == approved_root / "chunks_256":
        ignored.update(name for name in names if name != "hex")
    elif relative == approved_root / "chunks_256" / "hex":
        ignored.update(
            name for name in names if not name.startswith(WATER_STUDY_RUNTIME_LAYER_PREFIXES)
        )
    return ignored


def copy_runtime_files(root: Path, app_dir: Path) -> None:
    if app_dir.exists():
        shutil.rmtree(app_dir)
    app_dir.mkdir(parents=True)
    shutil.copy2(root / "main.py", app_dir / "main.py")
    source_root = root / "src"
    shutil.copytree(
        source_root,
        app_dir / "src",
        ignore=lambda directory, names: runtime_copy_ignored_names(
            source_root, Path(directory), names
        ),
    )


# Install the lifecycle gate after pointer helpers, before the runtime starts.
HOST_JS = (
    HOST_JS.replace(
        '  window.addEventListener("blur", cancelPointer, { passive: true });',
        Path(__file__).with_name("web_lifecycle.js").read_text(encoding="utf-8"),
    )
    .replace(
        '  document.addEventListener("visibilitychange", () => {\n'
        "    if (document.hidden) {\n"
        "      cancelPointer();\n"
        "    }\n"
        "  }, { passive: true });\n",
        "",
    )
    .replace("    down: false,", "    down: false,", 1)
)


def runtime_files(app_dir: Path) -> list[Path]:
    return sorted(path for path in app_dir.rglob("*") if path.is_file())


def source_build_id(app_dir: Path) -> str:
    digest = hashlib.sha256()
    for path in runtime_files(app_dir):
        relative = path.relative_to(app_dir)
        if relative == BUILD_INFO_RELATIVE_PATH:
            continue
        digest.update(str(relative).replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()[:WEB_HASH_LENGTH]


def build_info_text(build_id: str) -> str:
    return (
        "from __future__ import annotations\n\n"
        f"BUILD_ID = {json.dumps(build_id)}\n"
        'BUILD_LABEL = f"build {BUILD_ID}"\n'
    )


def write_build_info(app_dir: Path) -> str:
    build_id = source_build_id(app_dir)
    target = app_dir / BUILD_INFO_RELATIVE_PATH
    target.write_text(build_info_text(build_id), encoding="utf-8")
    return build_id


def write_zip_text(zf: zipfile.ZipFile, arcname: str, text: str) -> None:
    info = zipfile.ZipInfo(arcname, FIXED_ZIP_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, text.encode("utf-8"))


def write_zip_file(zf: zipfile.ZipFile, app_dir: Path, path: Path) -> None:
    arcname = str(Path(APP_NAME) / path.relative_to(app_dir))
    info = zipfile.ZipInfo(arcname, FIXED_ZIP_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, path.read_bytes())


def write_pyxapp(app_dir: Path, output: Path) -> None:
    with zipfile.ZipFile(output, "w") as zf:
        write_zip_text(zf, f"{APP_NAME}/{pyxel.APP_STARTUP_SCRIPT_FILE}", "main.py")
        for path in runtime_files(app_dir):
            write_zip_file(zf, app_dir, path)


def cache_busted_name(pyxapp: Path) -> str:
    digest = hashlib.sha256(pyxapp.read_bytes()).hexdigest()[:WEB_HASH_LENGTH]
    return f"{APP_NAME}-{digest}.pyxapp"


def cache_busted_version(pyxapp: Path) -> str:
    return cache_busted_name(pyxapp).removesuffix(".pyxapp")


def default_screen_size(root: Path) -> tuple[int, int]:
    config_path = root / "src" / "drift_with_me" / "data" / "game_config.json"
    runtime = json.loads(config_path.read_text(encoding="utf-8"))
    default_profile = runtime["display"]["default_profile"]
    width, height = runtime["display"]["profiles"][default_profile]
    return int(width), int(height)


def manifest_text(start_url: str) -> str:
    return (
        json.dumps(
            {
                "name": "DriftWithMe",
                "short_name": "DriftWithMe",
                "description": "A landscape pixel-art adventure with Jack and Fuse.",
                "start_url": start_url,
                "scope": "./",
                "display": "fullscreen",
                "display_override": ["fullscreen", "standalone"],
                "orientation": "landscape",
                "background_color": "#071016",
                "theme_color": "#071016",
            },
            indent=2,
        )
        + "\n"
    )


def write_host_assets(output_dir: Path, web_manifest: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "host.css").write_text(HOST_CSS, encoding="utf-8")
    (output_dir / "host.js").write_text(HOST_JS, encoding="utf-8")
    (output_dir / "manifest.webmanifest").write_text(web_manifest, encoding="utf-8")


def acceleration_script(root: Path) -> str:
    """Embed small standalone WASM modules; Python fallback if unavailable."""
    folder = root / "scripts" / "acceleration"
    if not all(
        (folder / name).is_file()
        for name in (
            "bridge.js",
            "ground_bridge.js",
            "map_cull.wasm",
            "ground_project.wasm",
        )
    ):
        return ""
    map_b64 = base64.b64encode((folder / "map_cull.wasm").read_bytes()).decode("ascii")
    ground_b64 = base64.b64encode((folder / "ground_project.wasm").read_bytes()).decode("ascii")
    bridge = (folder / "bridge.js").read_text(encoding="utf-8")
    ground_bridge = (folder / "ground_bridge.js").read_text(encoding="utf-8")
    return (
        "<script>\n" + bridge + "\n" + ground_bridge + "\n"
        "globalThis.__driftAccelMode = new URLSearchParams(location.search)"
        ".get('accel') || 'auto';\n"
        "try {\n"
        "  const wasm = s => new WebAssembly.Instance(new WebAssembly.Module("
        "Uint8Array.from(atob(s), c => c.charCodeAt(0)))).exports;\n"
        "  if (__driftAccelMode === 'auto') { "
        f"MapCullKernel.wasm=wasm('{map_b64}'); "
        f"GroundProjectKernel.e=wasm('{ground_b64}'); }}\n"
        "} catch (e) { console.warn('Acceleration fallback',e); "
        "globalThis.__driftAccelMode='python'; }\n"
        "</script>\n"
    )


def write_html(root: Path, pyxapp: Path, output: Path, web_manifest: str) -> None:
    base64_string = base64.b64encode(pyxapp.read_bytes()).decode("ascii")
    pyxapp_name = json.dumps(cache_busted_name(pyxapp), ensure_ascii=True)
    css_version = hashlib.sha256(HOST_CSS.encode("utf-8")).hexdigest()[:WEB_HASH_LENGTH]
    js_version = hashlib.sha256(HOST_JS.encode("utf-8")).hexdigest()[:WEB_HASH_LENGTH]
    manifest_version = hashlib.sha256(web_manifest.encode("utf-8")).hexdigest()[:WEB_HASH_LENGTH]
    screen_width, screen_height = default_screen_size(root)
    logical_size = json.dumps({"width": screen_width, "height": screen_height})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, '
        'viewport-fit=cover, user-scalable=no">\n'
        '<meta name="apple-mobile-web-app-capable" content="yes">\n'
        '<meta name="apple-mobile-web-app-title" content="DriftWithMe">\n'
        '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
        '<meta name="mobile-web-app-capable" content="yes">\n'
        f'<link rel="manifest" href="./manifest.webmanifest?v={manifest_version}">\n'
        f'<link rel="stylesheet" href="./host.css?v={css_version}">\n'
        f'<script src="https://cdn.jsdelivr.net/gh/kitao/pyxel@{pyxel.VERSION}/wasm/pyxel.js"></script>\n'
        "</head>\n"
        "<body>\n"
        '<div id="orientation-message">'
        "画面ロックを解除して端末を横にしてください。<br>"
        "Unlock screen rotation and turn your device sideways."
        "</div>\n"
        f"<script>window.__driftWithMeLogicalSize = {logical_size};</script>\n"
        f"{acceleration_script(root)}"
        f'<script src="./host.js?v={js_version}"></script>\n'
        "<script>\n"
        f'if (window !== window.top) launchPyxel({{ command: "play", name: {pyxapp_name}, '
        f'{DISABLED_GAMEPAD}, base64: "{base64_string}" }});\n'
        "</script>\n"
        "</body>\n"
        "</html>\n",
        encoding="utf-8",
    )


def build_web(root: Path, outputs: list[Path]) -> tuple[Path, ...]:
    build_dir = root / "web" / "build"
    app_dir = build_dir / APP_NAME
    build_dir.mkdir(parents=True, exist_ok=True)
    copy_runtime_files(root, app_dir)
    write_build_info(app_dir)

    pyxapp = build_dir / f"{APP_NAME}.pyxapp"
    pyxapp.unlink(missing_ok=True)
    write_pyxapp(app_dir, pyxapp)
    web_manifest = manifest_text(f"./index.html?v={cache_busted_version(pyxapp)}")
    resolved_outputs = []
    for output in outputs:
        resolved = output if output.is_absolute() else root / output
        write_host_assets(resolved.parent, web_manifest)
        write_html(root, pyxapp, resolved, web_manifest)
        resolved_outputs.append(resolved)
    return tuple(resolved_outputs)


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Build the DriftWithMe Pyxel web host.")
    parser.add_argument("--output", action="append", type=Path)
    args = parser.parse_args(argv)
    outputs = args.output or [Path(path) for path in DEFAULT_OUTPUTS]
    built = build_web(root, outputs)
    print("Built " + ", ".join(str(path.relative_to(root)) for path in built))
    print(f"Pyxel web runtime: {pyxel.VERSION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
