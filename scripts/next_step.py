#!/usr/bin/env python3
"""Shows the one step a project needs now, prints the guide for it, and records what the owner approved.

    kinearc next my-piece                                          what to do now
    kinearc next my-piece --done look --file look_b.png --pick "the rubber one"
    kinearc next my-piece --skip effects --why "the owner wants the song only"
    kinearc next my-piece --redo look                              reopen a step and everything after it
    kinearc next my-piece --reject "still feels flat"              the owner refused the film: back to the rough version
    kinearc next my-piece --reject "wrong idea" --back-to concept  the same, from an earlier step
    kinearc next my-piece --fix "move the name up"                 a small change to the film, allows one more render
    kinearc next my-piece --use artcraft                           the owner wants to edit it in the ArtCraft apps (or: code)
    kinearc next my-piece --list

The state lives under "steps" in design-manifest.json. `kinearc render` reads it: until the steps before the film are
done it only renders drafts. In a workflow with a rough version, every full render also waits for the owner's answer to the
one before. The words in --pick, --why, --reject and --fix must come from the owner, never from the AI.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from manifest_forge import WORKFLOWS, workflow_of

GATES = {1: "gate1_brief", 2: "gate2_styleframes", 3: "gate3_audio", 4: "gate4_final"}
MANIFEST = "design-manifest.json"
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
VIDEOS = (".mp4", ".mov", ".webm")
ARTCRAFT = "references/artcraft.md"
ARTCRAFT_SECTIONS = {"look": "## One owner per job", "effects": "## Sound", "sound": "## Sound", "rough": "## Order of work", "film": "## Order of work"}
FIX_LIMIT = 2  # small changes in a row before the film counts as refused


class Step(NamedTuple):
    name: str
    gate: int
    do: str
    heading: str  # section of the workflow guide that is printed with the step
    owner: bool = True  # needs the owner's words
    file: str = ""  # what --file must point to
    optional: bool = False
    also: tuple[tuple[str, str], ...] = ()  # sections of other guides that are printed with the step


FILM = Step("film", 4, "Build the whole piece and render it.", "## Build", False, "the rendered video")
FINAL = Step("final", 4, "Run `kinearc check`, look at the frames yourself, then show the owner the video.", "## Gate 4", True, "check.json from `kinearc check`")
STEPS: dict[str, tuple[Step, ...]] = {
    "music-led": (
        Step("concept", 1, "Show three animatics. The owner picks one.", "## Gate 1", True, "shot_plan.json of the picked concept"),
        Step("look", 2, "Show three finished stills in different looks. The owner picks one.", "## Gate 2", True, "the picked still"),
        Step("song-style", 3, "Ask the owner which song, clip or genre it should feel like. Make nothing yet.", "## Keep the number of rounds low"),
        Step("song", 3, "Make one song in that style and let the owner hear it.", "## Gate 3", True, "song_sources.json"),
        Step("rough", 4, "Block the whole piece with plain shapes, render it with --draft and let the owner watch it move.", "## Build", True, "the draft video", also=(
            ("references/motion-craft-taxonomy.md", "## 1. The 40 / 40 / 20 Motion-Energy Law"),
            ("references/flowing-transitions.md", "## Order of a transition"),
            ("references/flowing-transitions.md", "## Rules"),
        )),
        FILM._replace(do="Finish the approved rough version, render it once and show the owner.", owner=True),
        Step("effects", 4, "Add sound effects and let the owner hear them.", "## Build", True, "cues_balanced.json", True),
        FINAL,
    ),
    "narrated": (
        Step("script", 1, "Write the script and the storyboard. The owner confirms both.", "## Gate 1", True, "STORYBOARD.md"),
        Step("look", 2, "Show two or three finished stills. The owner picks one.", "## Gate 2", True, "the picked still"),
        Step("voice", 3, "Record or make the voice. The owner approves it before scene lengths are set.", "## Gate 3", True, "the voice file"),
        Step("sound", 3, "Add music and effects and let the owner hear them.", "## Gate 3", True, "the mix or cues_balanced.json", True),
        FILM._replace(heading="## Build and Gate 4"),
        FINAL._replace(heading="## Build and Gate 4"),
    ),
    "footage": (
        Step("cut", 1, "Choose what stays in and list the inserts. The owner confirms both.", "## Gate 1", True, "the prepared recording"),
        Step("look", 2, "Show a headline, a caption and an insert as stills. The owner approves them.", "## Gate 2", True, "one of the stills"),
        Step("sound", 3, "Clean the voice, add music and effects, and let the owner hear them.", "## Gate 3", True, "the mix or cues_balanced.json", True),
        FILM._replace(heading="## Build and Gate 4"),
        FINAL._replace(heading="## Build and Gate 4"),
    ),
    "clone-study": (
        Step("scope", 1, "Agree on the length and on whether the sound is rebuilt.", "## Gate 1"),
        Step("look", 2, "Measure the reference and show three rebuilt frames beside the original.", "## Measure and rebuild", True, "one of the comparisons"),
        FILM._replace(heading="## Find the small faults"),
        FINAL,
    ),
}


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a JSON object.")
    return data


def save(path: Path, data: dict) -> None:
    data["updated"] = now()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def steps_of(data: dict) -> tuple[Step, ...]:
    return STEPS[workflow_of(data)]


def is_done(data: dict, step: Step) -> bool:
    """A step counts when it was recorded, or when its whole gate was approved by hand with `manifest lock`."""
    if step.name in data.get("steps", {}):
        return True
    return step.gate < 4 and bool(((data.get("gates") or {}).get(GATES[step.gate]) or {}).get("approved"))


def current(data: dict) -> Step | None:
    return next((s for s in steps_of(data) if not is_done(data, s)), None)


def missing_before_film(data: dict) -> list[str]:
    steps = steps_of(data)
    return [s.name for s in steps[: [s.name for s in steps].index("film")] if not is_done(data, s)]


def find_manifest(project: str | Path) -> Path | None:
    """The manifest beside the project file, or one folder up."""
    folder = Path(project).resolve().parent
    return next((d / MANIFEST for d in (folder, folder.parent) if (d / MANIFEST).is_file()), None)


def waits_for_answers(data: dict) -> bool:
    """Whether full renders of the film are counted: only where a rough version comes first, and until the film is approved."""
    steps = {s.name: s for s in steps_of(data)}
    return "rough" in steps and not is_done(data, steps["film"])


def note_render(project: str | Path, out: str | Path) -> None:
    """Remember a finished full render, so that the next one waits for the owner's answer."""
    found = find_manifest(project)
    if not found:
        return
    data = load(found)
    if waits_for_answers(data):
        data["unanswered_render"] = str(out)
        save(found, data)


def answer(data: dict, kind: str, words: str, shown: str | None = None) -> None:
    words = words.strip()
    if not words:
        raise ValueError(f"--{kind} needs the owner's words.")
    if shown:  # a film exported from another program, which kinearc did not render
        data["unanswered_render"] = shown
    answers = data.setdefault("answers", [])
    if kind == "fix":
        if not waits_for_answers(data) or not data.get("unanswered_render"):
            raise ValueError("--fix is for a film the owner has just seen. There is no full render waiting for an answer. For a film exported from ArtCraft, add --file.")
        if len(answers) >= FIX_LIMIT and all(a["kind"] == "fix" for a in answers[-FIX_LIMIT:]):
            raise ValueError(f"{FIX_LIMIT} changes in a row did not settle it. Use --reject and go back to the rough version, or further with --back-to.")
    answers.append({"date": now(), "kind": kind, "words": words, "file": data.pop("unanswered_render", None)})


def render_block(project: str | Path) -> str | None:
    """Why a full render has to wait, or None."""
    found = find_manifest(project)
    if not found:
        return ("This project has no workflow yet. Run `kinearc next <folder>` and follow it. `--draft` renders a half-size draft, "
                'and `--no-workflow "reason"` renders a clip that is not a finished piece.')
    data = load(found)
    missing = missing_before_film(data)
    if missing:
        return f"Not approved yet: {', '.join(missing)}. Run `kinearc next {found.parent}`. Until then use --draft, which renders at half size."
    if waits_for_answers(data) and data.get("unanswered_render"):
        return (f'The owner has not answered the last full render ({data["unanswered_render"]}). Record the answer with `kinearc next {found.parent}` and '
                '--done film --pick, --reject or --fix. --draft still works.')
    return None


def section(guide: str, heading: str) -> str:
    text = (ROOT / guide).read_text(encoding="utf-8")
    m = re.search(rf"^{re.escape(heading)}(?![\w]).*?(?=^## |\Z)", text, re.S | re.M)
    if not m:
        raise ValueError(f"{guide} has no section {heading!r}.")
    return m.group(0).strip()


def evidence_problems(step: Step, path: Path) -> list[str]:
    """What is wrong with the file given for a step."""
    if step.name == "concept":
        from shot_check import check_plan

        return [i["message"] for i in check_plan(load(path).get("shots") or [])]
    if step.name == "look" and path.suffix.lower() not in PICTURES:
        return ["The look is approved from a finished still, so give a picture."]
    if step.name == "rough" and path.suffix.lower() not in VIDEOS:
        return ["The rough version is approved in motion, so give the draft video."]
    if step.name == "song":
        from song_sources import check

        return check(str(path))["problems"]
    if step.name == "final":
        res = load(path)
        if "checks" not in res:
            return [f"{path.name} was not written by `kinearc check`."]
        return [f"{name}: {'; '.join(map(str, r.get('problems') or ['failed']))}" for name, r in res["checks"].items() if not r["passed"]]
    return []


def finish(data: dict, folder: Path, name: str, file: str | None, pick: str | None) -> None:
    step = current(data)
    if step is None or step.name != name:
        raise ValueError(f"The step now is {step.name}, not {name}." if step else "Every step is done. Use --redo to reopen one.")
    if step.owner and not (pick or "").strip():
        raise ValueError(f"{name} needs the owner's answer: --pick \"their words\".")
    entry = {"date": now()}
    if step.file:
        if not file:
            raise ValueError(f"{name} needs --file: {step.file}.")
        path = next((p for p in (folder / file, Path(file)) if p.is_file()), None)
        if not path:
            raise FileNotFoundError(f"File not found: {file}")
        problems = evidence_problems(step, path)
        if problems:
            raise ValueError(f"{path.name} does not pass:\n- " + "\n- ".join(problems))
        entry["file"] = path.resolve().relative_to(folder.resolve()).as_posix() if path.resolve().is_relative_to(folder.resolve()) else str(path.resolve())
    if pick:
        entry["pick"] = pick.strip()
    data.setdefault("steps", {})[name] = entry
    if name == "film":
        data.pop("unanswered_render", None)
    sync_gates(data)


def sync_gates(data: dict) -> None:
    gates = data.setdefault("gates", {})
    for number, key in GATES.items():
        own = [s for s in steps_of(data) if s.gate == number]
        if own and all(s.name in data.get("steps", {}) for s in own):
            last = data["steps"][own[-1].name]
            gates[key] = {"approved": True, "pick": last.get("pick")}


def reopen(data: dict, name: str, keep: tuple[int, ...] = ()) -> list[str]:
    steps = steps_of(data)
    names = [s.name for s in steps]
    if name not in names:
        raise ValueError(f"Unknown step {name}. This workflow has {', '.join(names)}.")
    later = [s for s in steps[names.index(name):] if s.gate not in keep]
    # A gate approved by hand covers earlier steps too: keep those as their own records.
    for s in (s for s in steps if s not in later):
        if is_done(data, s):
            data.setdefault("steps", {}).setdefault(s.name, {"date": data.get("updated"), "pick": "approved with the gate"})
    data.pop("unanswered_render", None)
    for s in later:
        data.get("steps", {}).pop(s.name, None)
        data.setdefault("gates", {})[GATES[s.gate]] = {"approved": False, "pick": None}
    return [s.name for s in later]


def show(data: dict, folder: Path) -> str:
    steps, step, guide = steps_of(data), current(data), WORKFLOWS[workflow_of(data)]["guide"]
    title = f"{data.get('title')} ({workflow_of(data)})"
    if step is None:
        return f"{title}: every step is done."
    lines = [f"{title}: step {steps.index(step) + 1} of {len(steps)}, {step.name}", "", step.do, ""]
    earlier = [(s, data.get("steps", {}).get(s.name)) for s in steps[: steps.index(step)]]
    picks = [f"- {s.name}: {e.get('pick') or e.get('skipped')}" for s, e in earlier if e and (e.get("pick") or e.get("skipped"))]
    if picks:
        lines += ["Already decided:", *picks, ""]
    refused = [f"- {a['words']}" for a in data.get("answers", []) if a["kind"] == "reject"]
    if refused:
        lines += ["The owner refused earlier versions because:", *refused, "Update shot_plan.json to the new idea before building again.", ""]
    command = f'kinearc next "{folder}" --done {step.name}'
    if step.file:
        command += f" --file <{step.file}>"
    if step.owner:
        command += ' --pick "<the owner\'s words>"'
    lines += ["When it is done:", f"  {command}"]
    if step.optional:
        lines.append(f'Without it: kinearc next "{folder}" --skip {step.name} --why "<the owner\'s reason>"')
    sections = [(guide, step.heading), *step.also]
    if data.get("finish_in") == "artcraft" and step.name in ARTCRAFT_SECTIONS:
        lines += ["", "This piece is finished in ArtCraft. Where the two guides differ, the ArtCraft one counts."]
        sections.insert(0, (ARTCRAFT, ARTCRAFT_SECTIONS[step.name]))
    for source, heading in sections:
        lines += ["", f"From {source}:", "", section(source, heading)]
    return "\n".join(lines)


def start_text(folder: Path) -> str:
    rows = [f"- {name}: {wf['timed_by']} sets the timing" for name, wf in WORKFLOWS.items()]
    return "\n".join([f"{folder} has no {MANIFEST} yet. Choose the workflow by what sets the timing:", *rows, "", "Then:",
                      f'  kinearc manifest init "{folder}" --workflow <name> --title "<title>"', f'  kinearc next "{folder}"'])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kinearc next", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".", help="project folder")
    act = ap.add_mutually_exclusive_group()
    act.add_argument("--done", metavar="STEP")
    act.add_argument("--skip", metavar="STEP")
    act.add_argument("--redo", metavar="STEP")
    act.add_argument("--reject", metavar="WORDS", help="the owner refused the film: their words")
    act.add_argument("--fix", metavar="WORDS", help="the owner wants a small change to the film: their words")
    act.add_argument("--use", choices=("code", "artcraft"), help="where the piece is finished, as the owner chose")
    act.add_argument("--list", action="store_true", help="all steps and what was decided")
    ap.add_argument("--file")
    ap.add_argument("--pick", help="the owner's words")
    ap.add_argument("--why", help="the owner's reason for skipping")
    ap.add_argument("--back-to", metavar="STEP", help="with --reject: the step to start again from (default: rough, or film without one)")
    a = ap.parse_args(argv)
    if a.back_to and a.reject is None:
        ap.error("--back-to goes with --reject")
    changes = any(v is not None for v in (a.done, a.skip, a.redo, a.reject, a.fix, a.use))
    folder = Path(a.project)
    path = folder / MANIFEST
    if not path.is_file():
        print(start_text(folder))
        return 1 if changes or a.list else 0
    data = load(path)
    try:
        if a.done:
            finish(data, folder, a.done, a.file, a.pick)
        elif a.skip:
            step = current(data)
            if not step or step.name != a.skip or not step.optional:
                raise ValueError(f"{a.skip} cannot be skipped now. If the owner leaves the choice to you, record that with --done and --pick.")
            if not (a.why or "").strip():
                raise ValueError("--skip needs --why with the owner's reason.")
            data.setdefault("steps", {})[a.skip] = {"date": now(), "skipped": a.why.strip()}
            sync_gates(data)
        elif a.redo:
            print(f"Reopened: {', '.join(reopen(data, a.redo))}\n")
        elif a.reject is not None:
            names = [s.name for s in steps_of(data)]
            back = a.back_to or ("rough" if "rough" in names else "film")
            if back not in names[: names.index("film") + 1]:
                raise ValueError(f"--back-to takes one of {', '.join(names[: names.index('film') + 1])}.")
            answer(data, "reject", a.reject)
            # The owner refused the picture. A sound they approved stays, unless they go back to it.
            keep = () if next(s.gate for s in steps_of(data) if s.name == back) == 3 else (3,)
            print(f"Refused. Reopened: {', '.join(reopen(data, back, keep))}\n")
        elif a.fix is not None:
            if a.file and not (folder / a.file).is_file() and not Path(a.file).is_file():
                raise FileNotFoundError(f"File not found: {a.file}")
            answer(data, "fix", a.fix, a.file)
        elif a.use:
            data["finish_in"] = a.use
        elif a.list:
            for s in steps_of(data):
                e = data.get("steps", {}).get(s.name, {})
                print(f"[{'x' if is_done(data, s) else ' '}] {s.name}: {e.get('pick') or e.get('skipped') or e.get('file') or s.do}")
            return 0
    except (ValueError, KeyError, OSError) as e:
        print(f"[kinearc] {e}", file=sys.stderr)
        return 1
    if changes:
        save(path, data)
    print(show(data, folder))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
