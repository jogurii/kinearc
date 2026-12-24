#!/usr/bin/env python3
"""ComfyUI Local API Bridge for kinearc (auto-unloads VRAM after every job).

Usage:
  python comfy_bridge.py status
  python comfy_bridge.py run <workflow_api.json> --out <out_dir> [--prompt "..."] [--seed 42] [--timeout 240]
  python comfy_bridge.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_bridge  # noqa: E402

DEFAULT_URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188")
DEFAULT_WORKFLOW_DIR = Path(
    os.environ.get("KINEARC_COMFY_WORKFLOWS")
    or ai_bridge._read_dotenv_value(Path.home() / ".kinearc" / ".env", ("KINEARC_COMFY_WORKFLOWS",))
    or Path.home() / ".kinearc" / "workflows"
).expanduser()
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_json(url: str, data: dict | None = None, timeout: int = 15) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8") if data is not None else None,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    with _OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def resolve_workflow(raw: str) -> Path:
    p = Path(raw)
    if p.is_file():
        return p
    cand = DEFAULT_WORKFLOW_DIR / raw
    if cand.is_file():
        return cand
    if not raw.endswith(".json"):
        cand2 = DEFAULT_WORKFLOW_DIR / f"{raw}.json"
        if cand2.is_file():
            return cand2
    raise FileNotFoundError(f"Workflow not found: {raw} (also checked {DEFAULT_WORKFLOW_DIR})")


def patch_workflow(wf: dict, prompt_text: str | None = None, seed: int | None = None) -> dict:
    for _node_id, node in wf.items():
        inputs = node.get("inputs", {})
        cls = node.get("class_type", "")
        if prompt_text and cls in ("CLIPTextEncode", "CLIPTextEncodeFlux"):
            if "text" in inputs and "negative" not in str(node.get("_meta", {}).get("title", "")).lower():
                inputs["text"] = prompt_text
        if seed is not None and "seed" in inputs and isinstance(inputs["seed"], (int, float)):
            inputs["seed"] = int(seed)
    return wf


def cmd_status(base_url: str) -> None:
    try:
        stats = http_json(f"{base_url}/system_stats", timeout=5)
        devs = stats.get("devices", [])
        gpu = devs[0] if devs else {}
        print(json.dumps({
            "ok": True,
            "url": base_url,
            "workflow_dir": str(DEFAULT_WORKFLOW_DIR),
            "workflow_dir_exists": DEFAULT_WORKFLOW_DIR.is_dir(),
            "comfyui_version": stats.get("system", {}).get("comfyui_version"),
            "gpu": gpu.get("name"),
            "vram_total_mb": round(gpu.get("vram_total", 0) / (1024 * 1024)),
            "vram_free_mb": round(gpu.get("vram_free", 0) / (1024 * 1024)),
        }, indent=2))
    except Exception as e:
        print(json.dumps({
            "ok": False,
            "url": base_url,
            "workflow_dir": str(DEFAULT_WORKFLOW_DIR),
            "error": str(e),
        }))
        sys.exit(1)


def cmd_run(args: argparse.Namespace) -> None:
    wf_path = resolve_workflow(args.workflow)
    with wf_path.open("r", encoding="utf-8-sig") as f:
        wf = json.load(f)
    wf = patch_workflow(wf, prompt_text=args.prompt, seed=args.seed)
    client_id = str(uuid.uuid4())
    queued = http_json(f"{args.url}/prompt", {"prompt": wf, "client_id": client_id})
    pid = queued["prompt_id"]
    deadline = time.time() + args.timeout
    hist = None
    while time.time() < deadline:
        h = http_json(f"{args.url}/history/{pid}")
        if pid in h:
            hist = h[pid]
            break
        time.sleep(0.8)
    if not hist:
        print(json.dumps({"ok": False, "error": "timeout", "prompt_id": pid}))
        sys.exit(1)
    os.makedirs(args.out, exist_ok=True)
    saved = []
    for _nid, out_node in hist.get("outputs", {}).items():
        for key in ("images", "gifs", "videos"):
            for item in out_node.get(key, []):
                fn = item["filename"]
                qs = urllib.parse.urlencode({
                    "filename": fn,
                    "subfolder": item.get("subfolder", ""),
                    "type": item.get("type", "output"),
                })
                dest = os.path.join(args.out, fn)
                with _OPENER.open(f"{args.url}/view?{qs}", timeout=60) as resp, open(dest, "wb") as out_f:
                    out_f.write(resp.read())
                saved.append(dest)
    if args.free_vram:
        try:
            http_json(f"{args.url}/free", {"unload_models": True, "free_memory": True}, timeout=10)
        except Exception:
            pass
    print(json.dumps({"ok": True, "workflow": str(wf_path), "prompt_id": pid, "files": saved, "vram_freed": bool(args.free_vram)}, indent=2))


def self_test() -> None:
    sample = {
        "1": {"class_type": "CLIPTextEncode", "_meta": {"title": "Positive"}, "inputs": {"text": "old"}},
        "2": {"class_type": "CLIPTextEncode", "_meta": {"title": "Negative"}, "inputs": {"text": "blurry"}},
        "3": {"class_type": "KSampler", "inputs": {"seed": 1}},
    }
    patched = patch_workflow(sample, prompt_text="editorial illustration", seed=99)
    assert patched["1"]["inputs"]["text"] == "editorial illustration"
    assert patched["2"]["inputs"]["text"] == "blurry"
    assert patched["3"]["inputs"]["seed"] == 99
    print(json.dumps({"ok": True, "self_test": "comfy_bridge passed"}))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="ComfyUI Local API Bridge for kinearc")
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--self-test", action="store_true")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("status", help="Check local ComfyUI server and VRAM")
    r = sub.add_parser("run", help="Run an API-format workflow JSON and save outputs")
    r.add_argument("workflow", help="Path or template name inside D:\\ComfyUI\\workflows\\kinearc")
    r.add_argument("--out", required=True)
    r.add_argument("--prompt", default=None)
    r.add_argument("--seed", type=int, default=None)
    r.add_argument("--timeout", type=int, default=240)
    r.add_argument("--no-free-vram", dest="free_vram", action="store_false", default=True)
    args = p.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    if args.cmd == "status":
        cmd_status(args.url)
        return 0
    if args.cmd == "run":
        cmd_run(args)
        return 0
    p.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
