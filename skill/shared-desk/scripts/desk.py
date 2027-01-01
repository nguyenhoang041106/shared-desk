#!/usr/bin/env python3
"""The shared desk: a small task board for Claude chats.

One file, Desk.md, holds every open task. A chat never reads that file. It runs
this program, which prints a capped amount of text however large the desk gets.

    desk.py add            tasks as JSON on standard input
    desk.py next [N]       take the next task, or task N
    desk.py carry-on [N]   take over a task whose chat has stopped
    desk.py save KEY       handover note on standard input
    desk.py done KEY       result on standard input
    desk.py tell N         the user's words about task N on standard input
    desk.py board [PAGE]   show the board, twelve tasks to a page
    desk.py first N        move task N to the top
    desk.py drop N         take task N off the desk
    desk.py again          repeat the last change on a fresh copy of Desk.md

Needs Python 3.8 or newer and nothing else. It starts nothing and sends nothing.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
import time
import unicodedata
from datetime import datetime, timedelta, timezone

VERSION = "1.0.0"

# Limits in characters. The sum of what one command prints stays below OUTPUT.
OUTPUT = 4000
TITLE, GOAL, NOTE, READ, QUESTION = 70, 900, 1500, 400, 200
BOARD_LINES = 12
OPEN_TASKS = 40
STALE_HOURS = 3         # a task without a save for this long counts as stopped
STAMPS = 20
ZONE = timezone(timedelta(hours=7))

STAGED = "/mnt/user-data/uploads/Claude desk"
OUT = "/mnt/user-data/outputs/Claude desk"
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


class Problem(Exception):
    """Something the chat or the user has to know. Nothing was changed."""


# ---------------------------------------------------------------- small helpers

def now():
    fixed = os.environ.get("DESK_NOW")
    if fixed:
        return datetime.strptime(fixed, "%Y-%m-%d %H:%M")
    return datetime.now(ZONE).replace(tzinfo=None, second=0, microsecond=0)


def stamp(moment):
    return moment.strftime("%Y-%m-%d %H:%M")


def clean(text, one_line=False):
    text = unicodedata.normalize("NFC", str(text)).replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(c for c in text
                   if c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cs", "Zl", "Zp"))
    return " ".join(text.split()) if one_line else text.strip()


def shorten(text, limit, tail="..."):
    if len(text) <= limit:
        return text
    kept = text[:limit - len(tail)]
    space = max(kept.rfind(" "), kept.rfind("\n"))
    if space > len(kept) * 0.7:
        kept = kept[:space]
    return kept.rstrip() + tail


def file_title(title):
    safe = re.sub(r'[<>:"/\\|?*]', " ", title)
    return shorten(" ".join(safe.split()), 60, "").rstrip(" .") or "task"


# -------------------------------------------------------------------- the desk

FIELDS = ("state", "key", "saved", "after", "read", "waits for")
STATES = ("open", "working", "waiting")


class Desk:
    def __init__(self):
        self.revision, self.next_number = 0, 1
        self.stamps, self.tasks, self.lately = [], [], []
        self.files = {}         # new files of this command: name -> text

    # Reading is strict. A file that somebody changed by hand in a way that is
    # not understood is never written over.
    @classmethod
    def read(cls, text):
        desk, task, part = cls(), None, None
        seen = False
        for number, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
            def odd(why):
                return Problem(f"Desk.md, line {number}: {why}. Nothing was changed. "
                               "Look at that line only and repair it, or ask the user.")
            bare = line.rstrip()
            if line.startswith(">"):
                if part is None:
                    raise odd("quoted text outside a task")
                part.append(line[2:] if line.startswith("> ") else line[1:])
            elif not bare:
                continue
            elif bare.startswith("# "):
                seen = True
            elif bare == "## Done lately":
                task, part = None, None
            elif bare.startswith("## "):
                found = re.match(r"## (\d+)\. (.+)$", bare)
                if not found:
                    raise odd("a task needs a heading such as '## 12. Title'")
                task = {"number": int(found[1]), "title": found[2], "state": "open", "key": "",
                        "saved": "", "after": [], "read": [], "waits for": "",
                        "goal": [], "note": [], "earlier": []}
                if desk.find(task["number"]):
                    raise odd(f"task {found[1]} is there twice")
                desk.tasks.append(task)
                part = None
            elif bare.startswith("### "):
                name = {"### Goal": "goal", "### Note": "note",
                        "### Earlier notes": "earlier"}.get(bare)
                if task is None or name is None:
                    raise odd("this heading is not known")
                part = task[name]
            elif bare.startswith("- ") and task is None and seen:
                desk.lately.append(bare[2:])
            elif ":" in bare:
                name, value = (s.strip() for s in bare.split(":", 1))
                part = None
                try:
                    if task is None and name == "revision":
                        desk.revision = int(value)
                    elif task is None and name == "next number":
                        desk.next_number = int(value)
                    elif task is None and name == "last changes":
                        desk.stamps = value.split()
                    elif task is not None and name in FIELDS:
                        if name == "after":
                            task[name] = [int(n) for n in value.split(",") if n.strip()]
                        elif name == "read":
                            task[name].append(value)
                        else:
                            task[name] = value
                        if name == "saved" and value:
                            datetime.strptime(value, "%Y-%m-%d %H:%M")
                        if name == "state" and value not in STATES:
                            raise ValueError
                    else:
                        raise odd("this line is not known")
                except ValueError:
                    raise odd("this value is not understood")
            else:
                raise odd("this line is not known")
        if not seen:
            raise Problem("Desk.md is empty or not a desk. Nothing was changed.")
        for task in desk.tasks:
            for name in ("goal", "note", "earlier"):
                task[name] = "\n".join(task[name])
        if desk.tasks:
            desk.next_number = max(desk.next_number, max(t["number"] for t in desk.tasks) + 1)
        return desk

    def text(self):
        out = ["# Claude desk", "",
               f"revision: {self.revision}", f"next number: {self.next_number}",
               "last changes: " + " ".join(self.stamps[-STAMPS:]), ""]
        for task in self.tasks:
            out += [f"## {task['number']}. {task['title']}", "", f"state: {task['state']}"]
            for name in ("key", "saved", "waits for"):
                if task[name]:
                    out.append(f"{name}: {task[name]}")
            if task["after"]:
                out.append("after: " + ", ".join(map(str, task["after"])))
            out += [f"read: {name}" for name in task["read"]]
            out.append("")
            for heading, name in (("Goal", "goal"), ("Note", "note"), ("Earlier notes", "earlier")):
                if task[name]:
                    out += [f"### {heading}", ""]
                    out += [("> " + line).rstrip() for line in task[name].split("\n")]
                    out.append("")
        out += ["## Done lately", ""] + ["- " + line for line in self.lately[:5]] + [""]
        return "\n".join(out)

    def find(self, number):
        return next((t for t in self.tasks if t["number"] == number), None)

    def need(self, number):
        task = self.find(number)
        if not task:
            raise Problem(f"There is no open task {number}. If it is finished, its file is in Done, "
                          f"with {number:04d} in front.")
        return task

    def held(self, key):
        for task in self.tasks:
            if task["key"] and task["key"] == key:
                return task
        raise Problem(f"Key {key} holds no task any more: another chat took the task over, or it is "
                      "finished. Nothing was changed. Do not save over it. Tell the user what this "
                      "chat has that the other one may lack.")

    def stopped(self, task, moment):
        if task["state"] != "working":
            return False
        if not task["saved"]:
            return True
        age = moment - datetime.strptime(task["saved"], "%Y-%m-%d %H:%M")
        return age >= timedelta(hours=STALE_HOURS) or age < timedelta(hours=-STALE_HOURS)

    def blocked(self, task):
        return [n for n in task["after"] if self.find(n)]

    def fit(self, task, name, text, limit):
        """Keep a text within its limit. What does not fit goes into a file."""
        if len(text) <= limit:
            return text
        path = f"Files/{task['number']:04d} full {name} - {self.revision}.md"
        self.files[path] = text + "\n"
        return shorten(text, limit, f"\n(Cut. Whole text: {path})")

    def fit_reading(self, task):
        if sum(map(len, task["read"])) + 3 * len(task["read"]) > READ:
            path = f"Files/{task['number']:04d} reading list - {self.revision}.md"
            self.files[path] = "\n".join(task["read"]) + "\n"
            task["read"] = [path]


# -------------------------------------------------------------------- commands

def add(desk, given, moment, key):
    try:
        items = json.loads(given)
    except ValueError as error:
        raise Problem(f"The tasks are not valid JSON ({error}). Nothing was changed.")
    items = items if isinstance(items, list) else [items]
    if not items or not all(isinstance(i, dict) and clean(i.get("title", "")) for i in items):
        raise Problem("Each task needs a title. Nothing was changed.")
    if len(desk.tasks) + len(items) > OPEN_TASKS:
        raise Problem(f"The desk holds {len(desk.tasks)} open tasks and takes {OPEN_TASKS} at most. "
                      "Nothing was changed. Put them together, or finish or drop some first.")
    lines = []
    for item in items:
        number = desk.next_number
        title = clean(item["title"], True)
        goal = clean(item.get("goal", ""))
        if len(title) > TITLE:
            goal = f"{title}\n{goal}".strip()
            title = shorten(title, TITLE)
        task = {"number": number, "title": title, "state": "open", "key": "", "saved": "",
                "after": [], "read": [], "waits for": "", "note": "", "earlier": ""}
        after = item.get("after") or []
        for one in after if isinstance(after, list) else [after]:
            if one == "above":
                if not lines:
                    raise Problem('"after": "above" needs a task above it. Nothing was changed.')
                one = number - 1
            if not str(one).isdigit() or not desk.find(int(one)):
                raise Problem(f"\"after\": {one} is not an open task. Nothing was changed.")
            task["after"].append(int(one))
        task["goal"] = desk.fit(task, "goal", goal, GOAL)
        read = item.get("read") or []
        read = read if isinstance(read, list) else [read]
        task["read"] = [clean(r, True) for r in read if clean(r, True)]
        desk.fit_reading(task)
        desk.tasks.append(task)
        desk.next_number += 1
        lines.append(f"{number}. {title}")
    shown = lines[:BOARD_LINES]
    if len(lines) > len(shown):
        shown.append(f"and {len(lines) - len(shown)} more")
    return "On the desk now:\n" + "\n".join(shown)


def take(desk, task, moment, key):
    was, saved = task["state"], task["saved"]
    task.update(state="working", key=key, saved=stamp(moment))
    question, task["waits for"] = task["waits for"], ""
    # Cut again here: somebody may have typed more into Desk.md by hand.
    out = [f"TASK {task['number']}. {shorten(task['title'], TITLE)}", f"Key: {key}"]
    if task["goal"]:
        out += ["Goal:", shorten(task["goal"], GOAL, "\n(Cut. The rest is in Desk.md.)")]
    if task["read"]:
        out.append("Read first: " + shorten(" | ".join(task["read"]), READ))
    if was == "waiting":
        out.append(f"It waited for the user's answer to: {shorten(question, QUESTION)}")
    if was == "working":
        out.append(f"Taken over. The chat before wrote to the desk last at {saved}, now it is {stamp(moment)[11:]}.")
    if task["note"]:
        out += ["Handover note of the chat before:",
                shorten(task["note"], NOTE, "\n(Cut. The rest is in Desk.md.)")]
    elif was == "working":
        out.append("It left no note. "
                   f"Look for files with {task['number']:04d} in front in Files.")
    out.append(f"Name its files like: Files/{task['number']:04d} short name.ext")
    waiting = [t for t in desk.tasks if t["state"] == "waiting"]
    counts = f"Others: {sum(t['state'] == 'open' for t in desk.tasks)} open, " \
             f"{sum(t['state'] == 'working' for t in desk.tasks) - 1} in work, " \
             f"{len(waiting)} waiting for the user"
    if waiting:
        first = waiting[0]
        counts += f". Oldest question, {first['number']}: {shorten(first['waits for'], 100)}"
    return "\n".join(out + [counts])


def next_task(desk, number, moment, key):
    if number:
        task = desk.need(number)
        if task["state"] == "working" and not desk.stopped(task, moment):
            raise Problem(f"A chat is working on task {number}, last save {task['saved']}. Nothing was "
                          f"changed. If the user says that chat has stopped, run: carry-on {number}")
        return take(desk, task, moment, key)
    for task in desk.tasks:                        # stopped halfway comes first
        if desk.stopped(task, moment):
            return take(desk, task, moment, key)
    for task in desk.tasks:
        if task["state"] == "open" and not desk.blocked(task):
            return take(desk, task, moment, key)
    raise Problem("No task is free.\n" + board(desk, moment))


def carry_on(desk, number, moment, key, call):
    if "took" in call:                          # repeated: the same task, unless it moved on
        number = call["took"]
        if desk.need(number)["key"] != call["from"]:
            raise Problem(f"Another chat took task {number} over first. Nothing was changed. Tell the user.")
    if number:
        call["from"] = desk.need(number)["key"]
        return take(desk, desk.need(number), moment, key)
    working = [t for t in desk.tasks if t["state"] == "working"]
    if len(working) == 1:
        call["from"] = working[0]["key"]
        return take(desk, working[0], moment, key)
    if not working:
        raise Problem("No task stopped halfway.\n" + board(desk, moment))
    raise Problem("More than one task is in work. Ask the user which one, then run: carry-on N\n"
                  + "\n".join(line(desk, t, moment) for t in working[:BOARD_LINES]))


def save(desk, key, text, moment, wait, release):
    task = desk.held(key)
    text = clean(text)
    if not text:
        raise Problem("The note is empty. Nothing was changed.")
    if task["note"]:
        task["earlier"] = f"{task['earlier']}\n\n[replaced {stamp(moment)}]\n{task['note']}".strip()
    task["note"] = desk.fit(task, "note", text, NOTE)
    task["saved"] = stamp(moment)
    task["state"] = "working"
    task["waits for"] = ""
    if wait:
        question = clean(wait, True)
        task.update(state="waiting", **{"waits for": shorten(question, QUESTION)})
        if len(question) > QUESTION:
            task["note"] = desk.fit(task, "note with the question", f"{question}\n\n{text}", NOTE)
        return f"Saved. Task {task['number']} waits for the user's answer. Key {key} stays valid."
    if release:
        task.update(state="open", key="")
        return f"Saved. Task {task['number']} is free for any chat."
    return f"Saved. Key {key} stays valid."


def finish(desk, task, moment, text, word):
    number, title = task["number"], task["title"]
    path = f"Done/{number:04d} {file_title(title)}.md"
    out = [f"# {number}. {title}", "", f"{word}: {stamp(moment)}", ""]
    for heading, body in (("Result", desk.fit(task, "result", text, NOTE)), ("Goal", task["goal"]),
                          ("Read first", "\n".join(task["read"])),
                          ("Last handover note", task["note"])):
        if body:
            out += [f"## {heading}", "", body, ""]
    desk.files[path] = "\n".join(out)
    if task["earlier"]:
        desk.files[f"Done/{number:04d} earlier notes.md"] = task["earlier"] + "\n"
    desk.tasks.remove(task)
    desk.lately.insert(0, f"{stamp(moment)[:10]} {word.lower()}: {number}. {title}")
    del desk.lately[5:]
    for other in desk.tasks:
        if number in other["after"]:
            other["read"].insert(0, path)
            desk.fit_reading(other)
    return path


def tell(desk, number, text, moment):
    task = desk.need(number)
    text = clean(text)
    if not text:
        raise Problem("There is no text. Nothing was changed.")
    if task["state"] == "working" and not desk.stopped(task, moment):
        raise Problem(f"A chat is working on task {number}. Nothing was changed. Ask the user to say it "
                      "there, or take the task over with carry-on.")
    # The newest words come first, so that a cut never takes them away.
    asked = f" (asked: {task['waits for']})" if task["waits for"] else ""
    task["goal"] = desk.fit(task, "goal", f"User, {stamp(moment)[:10]}{asked}, goes before anything below: {text}\n{task['goal']}".strip(),
                            GOAL)
    if task["state"] == "waiting":
        task.update(state="open", key="", **{"waits for": ""})
    return f"Added to task {number}."


def done(desk, key, text, moment):
    task = desk.held(key)
    text = clean(text)
    if not text:
        raise Problem("The result is empty. Nothing was changed.")
    path = finish(desk, task, moment, text, "Done")
    free = sum(t["state"] == "open" and not desk.blocked(t) for t in desk.tasks)
    return f"Task {task['number']} is done, result in {path}\nFree tasks left: {free}"


def drop(desk, number, moment):
    task = desk.need(number)
    finish(desk, task, moment, "", "Dropped")
    return f"Task {number} is off the desk. Its text is kept in Done."


def first(desk, number, moment):
    task = desk.need(number)
    desk.tasks.remove(task)
    desk.tasks.insert(0, task)
    return f"Task {number} is at the top."


def line(desk, task, moment):
    state = task["state"]
    if state == "waiting":
        state = "waits for the user: " + shorten(task["waits for"], 100)
    elif state == "working":
        state = "stopped halfway" if desk.stopped(task, moment) else "in work"
        if task["saved"]:
            last = datetime.strptime(task["saved"], "%Y-%m-%d %H:%M")
            minutes = max(0, int((moment - last).total_seconds() // 60))
            state += f", last save {minutes} min ago" if minutes < 180 else f", last save {task['saved']}"
    elif desk.blocked(task):
        state = "after " + ", ".join(map(str, desk.blocked(task)[:5]))
    return f"{task['number']}. {shorten(task['title'], TITLE)} ({state})"


def board(desk, moment, page=1):
    if not desk.tasks:
        return "The desk is empty."
    rank = {"waiting": 0, "working": 1, "open": 2}
    ordered = sorted(desk.tasks, key=lambda t: rank[t["state"]])
    pages = (len(ordered) + BOARD_LINES - 1) // BOARD_LINES
    page = min(max(page, 1), pages)
    shown = [line(desk, t, moment) for t in ordered[(page - 1) * BOARD_LINES:page * BOARD_LINES]]
    if pages > 1:
        shown.append(f"{len(ordered)} tasks, page {page} of {pages}")
    return "\n".join(shown)


CHANGES = ("add", "next", "carry-on", "save", "done", "tell", "first", "drop")


def run(desk, call, moment):
    """One change. Returns what the chat gets to see."""
    desk.revision += 1
    name, target, given, key = call["name"], call["target"], call["given"], call["stamp"]
    number = None
    if name in ("next", "carry-on", "tell", "first", "drop") and target:
        if not target.isdigit():
            raise Problem(f"{name} takes a task number, not '{shorten(target, 40)}'.")
        number = int(target)
    if name in ("tell", "first", "drop") and not number or name in ("save", "done") and not target:
        raise Problem(f"{name} needs a {'key' if name in ('save', 'done') else 'task number'}.")
    if name == "add":
        said = add(desk, given, moment, key)
    elif name == "next":
        said = next_task(desk, number, moment, key)
    elif name == "carry-on":
        said = carry_on(desk, number, moment, key, call)
    elif name == "save":
        said = save(desk, target, given, moment, call["wait"], call["release"])
    elif name == "done":
        said = done(desk, target, given, moment)
    elif name == "tell":
        said = tell(desk, number, given, moment)
    elif name == "first":
        said = first(desk, number, moment)
    else:
        said = drop(desk, number, moment)
    desk.stamps = (desk.stamps + [key])[-STAMPS:]
    if name in ("next", "carry-on"):
        call["took"] = desk.held(key)["number"]
    return said


# --------------------------------------------------------------- files and modes

def load(folder):
    path = os.path.join(folder, "Desk.md")
    try:
        with open(path, "rb") as file:
            data = file.read()
    except FileNotFoundError:
        raise Problem(f"There is no Desk.md in {folder}. Copy Desk.md from the user's computer first "
                      "(stage it), or give the folder with --folder.")
    try:
        return data, data.decode("utf-8")
    except UnicodeDecodeError:
        raise Problem("Desk.md is not UTF-8 text. Nothing was changed.")


def write(folder, name, text):
    path = os.path.join(folder, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part = f"{path}.{secrets.token_hex(4)}.part"
    with open(part, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    for attempt in range(40):
        try:
            os.replace(part, path)
            return
        except PermissionError:             # Windows: somebody has it open for a moment
            if attempt == 39:
                os.remove(part)
                raise Problem(f"{name} is in use by another program. Nothing was changed.")
            time.sleep(0.05)


class Lock:
    """Keeps two runs in the same folder apart. The file stays, only the lock goes."""

    def __init__(self, folder):
        self.path = os.path.join(folder, ".desk-lock")

    def __enter__(self):
        self.file = open(self.path, "a+b")
        end = time.monotonic() + 30
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.file.seek(0)
                    msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except (BlockingIOError, PermissionError):
                if time.monotonic() > end:
                    self.file.close()
                    raise Problem("Another chat is writing to the desk. Nothing was changed. Try again.")
                time.sleep(0.02)
            except OSError:                 # this kind of folder has no locks
                return self

    def __exit__(self, *_):
        self.file.close()


def in_folder(folder, call, moment):
    """The folder is open to this program: change it there."""
    with Lock(folder):
        before, text = load(folder)
        desk = Desk.read(text)
        said = run(desk, call, moment)
        if load(folder)[0] != before:
            raise Problem("Desk.md changed at the same moment. Nothing was changed. Run it again.")
        for name, body in desk.files.items():
            write(folder, name, body)
        write(folder, "Desk.md", desk.text())
    return said


def on_copy(staged, out, call, moment):
    """Only a copy is here. Leave the changed files in `out`, to be put back.

    Commands given before the copy was put back build on each other. `again`
    repeats them on a fresh copy and leaves out those that arrived after all.
    """
    memory = os.path.join(tempfile.gettempdir(), "shared-desk-" +
                          hashlib.sha256(os.path.abspath(staged).encode()).hexdigest()[:12] + ".json")
    data, text = load(staged)
    print_of = hashlib.sha256(data).hexdigest()
    try:
        with open(memory, encoding="utf-8") as file:
            old = json.load(file)
    except (OSError, ValueError):
        old = {"base": "", "calls": [], "files": []}
    desk = Desk.read(text)
    if call["name"] == "again":
        calls = old["calls"]
        if not calls:
            raise Problem("There is nothing to repeat.")
        calls = [c for c in calls if c["stamp"] not in desk.stamps]
        if not calls:
            return "Everything had arrived. Nothing to put back."
    else:
        calls = (old["calls"] if old["base"] == print_of else []) + [call]
    files, said = {}, ""
    for position, one in enumerate(calls):
        desk.files, took = {}, one.get("took")
        said = run(desk, one, moment)
        files.update(desk.files)
        if took and took != one["took"] and any(c["target"] == one["stamp"] for c in calls[position:]):
            raise Problem(f"Another chat got task {took} first, so this chat never held it. Nothing was "
                          "changed. Keep what you made as a new file in Files, tell the user, and run "
                          "next on the fresh copy if there is more to do.")
        if took and took == one["took"]:
            said = f"Same task as before.\n{said}"
        elif took:
            said = f"Another chat got task {took} first. Forget it, this is yours:\n{said}"
    files["Desk.md"] = desk.text()
    for name in old["files"]:                   # what the last command left here
        if name not in files and os.path.isfile(os.path.join(out, *name.split("/"))):
            os.remove(os.path.join(out, *name.split("/")))
    for name, body in files.items():
        write(out, name, body)
    with open(memory, "w", encoding="utf-8") as file:
        json.dump({"base": print_of, "calls": calls, "files": list(files)}, file)
    new = [n for n in files if n != "Desk.md"]
    tail = f"\nPUT BACK NOW from {out}: " + "".join(f"new file {n}, " for n in new[:4])
    if len(new) > 4:
        tail += f"the {len(new) - 4} other new files there, "
    return shorten(said, OUTPUT - len(tail) - 8) + tail + "Desk.md"


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="desk.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=CHANGES + ("board", "again"))
    parser.add_argument("target", nargs="?", default="", help="task number, key or page")
    parser.add_argument("--wait", default="", metavar="QUESTION", help="save: the user has to answer")
    parser.add_argument("--release", action="store_true", help="save: give the task back")
    parser.add_argument("--folder", help="the desk folder itself, when it can be opened from here")
    parser.add_argument("--staged", default=STAGED, help="folder with the copy of Desk.md")
    parser.add_argument("--out", default=OUT, help="where the changed files go")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    given = sys.stdin.read() if args.command in ("add", "save", "done", "tell") else ""
    call = {"name": args.command, "target": args.target, "given": given, "wait": args.wait,
            "release": args.release, "stamp": "".join(secrets.choice(ALPHABET) for _ in range(5))}
    try:
        if args.command == "board":
            said = board(Desk.read(load(args.folder or args.staged)[1]), now(),
                         int(args.target) if args.target.isdigit() else 1)
        elif args.folder:
            if args.command == "again":
                raise Problem("With --folder, just run the command again.")
            said = in_folder(args.folder, call, now())
        else:
            said = on_copy(args.staged, args.out, call, now())
    except Problem as problem:
        print(shorten(str(problem), OUTPUT))
        return 1
    print(shorten(said, OUTPUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
