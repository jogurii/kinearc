"""Optional local AI models (sound, music, voice, image, 3D, video) through the separate local-ai-forge skill. Never switches model or machine by itself."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HOME_URL = "https://github.com/jogurii/local-ai-forge"


def find_tool() -> Path | None:
    """local_ai.py from $LOCAL_AI_FORGE_DIR, or from a local-ai-forge folder next to this skill."""
    root = os.environ.get("LOCAL_AI_FORGE_DIR")
    tool = (Path(root) if root else Path(__file__).resolve().parents[2] / "local-ai-forge") / "scripts" / "local_ai.py"
    return tool if tool.is_file() else None


def blockers(kind: str, where: str = "pc") -> list[str]:
    """Why `kind` (sfx, music, voice, image, model3d, video) cannot run on `where` (pc or colab). Empty means ready."""
    tool = find_tool()
    if not tool:
        return [f"local-ai-forge is not installed next to this skill ({HOME_URL})"]
    proc = subprocess.run([sys.executable, str(tool), "status"], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode:
        return [f"local-ai-forge status failed: {proc.stderr[-300:]}"]
    models = [m for m in json.loads(proc.stdout)["models"].values() if m["kind"] == kind and m["where"] == where]
    return [b for m in models for b in m["blockers"]] if models else [f"this version of local-ai-forge has no {kind} model; update it ({HOME_URL})"]


def run(jobs: list[dict[str, Any]], out_dir: str | Path, where: str, gpu_lock: str | Path) -> dict[str, Any]:
    """jobs: see SKILL.md of local-ai-forge. Writes <out_dir>/<name>_<k>.<wav|png|glb|mp4>, k from 1."""
    tool = find_tool()
    if not tool:
        raise RuntimeError(blockers(jobs[0]["kind"], where)[0])
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "jobs.json"
        spec.write_text(json.dumps(jobs), encoding="utf-8")
        proc = subprocess.run([sys.executable, str(tool), "run", str(spec), str(out_dir), "--where", where], stdout=subprocess.PIPE,
                              text=True, encoding="utf-8", env={**os.environ, "LOCAL_AI_FORGE_GPU_LOCK": str(gpu_lock)})
    line = [ln for ln in proc.stdout.splitlines() if ln.startswith("@@RESULT@@")]
    result = json.loads(line[-1][len("@@RESULT@@"):]) if line else {"ok": False, "error": "no result, see the messages above"}
    if not result["ok"]:
        other = "Colab" if where == "pc" else "this PC"
        raise RuntimeError(f"local-ai-forge ({where}) failed: {result['error']}. Ask the owner before switching to {other}.")
    return result
