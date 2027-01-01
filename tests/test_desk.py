import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "skill", "shared-desk", "scripts", "desk.py")
sys.path[:0] = [os.path.dirname(SCRIPT), HERE]
sys.dont_write_bytecode = True

import desk as tool                                                  # noqa: E402
from device import Device, Refused                                  # noqa: E402

START = "# Claude desk\n\nrevision: 0\nnext number: 1\nlast changes:\n\n## Done lately\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = self.make("computer")
        self.write(START)
        self.time = datetime(2027, 1, 1, 9, 0)

    def make(self, name):
        path = os.path.join(self.temp.name, name)
        for sub in ("", "Done", "Files"):
            os.makedirs(os.path.join(path, sub), exist_ok=True)
        return path

    def write(self, text, encoding="utf-8"):
        with open(os.path.join(self.home, "Desk.md"), "w", encoding=encoding, newline="") as f:
            f.write(text)

    def text(self, name="Desk.md"):
        with open(os.path.join(self.home, *name.split("/")), encoding="utf-8") as f:
            return f.read()

    def names(self, folder):
        return sorted(os.listdir(os.path.join(self.home, folder)))

    def desk(self):
        return tool.Desk.read(self.text())

    def run_desk(self, *args, given="", place=None, ok=True):
        env = dict(os.environ, DESK_NOW=self.time.strftime("%Y-%m-%d %H:%M"), TMP=self.temp.name,
                   TEMP=self.temp.name, TMPDIR=self.temp.name)
        made = subprocess.run([sys.executable, "-B", SCRIPT, *args,
                               *(place or ["--folder", self.home])],
                              input=given.encode(), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env=env)
        out = made.stdout.decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(made.stderr, b"", made.stderr.decode("utf-8", "replace"))
        self.assertLessEqual(len(out), tool.OUTPUT + 1)
        if ok is not None:
            self.assertEqual(made.returncode, 0 if ok else 1, out)
        return out

    def add(self, *titles, **more):
        return self.run_desk("add", given=json.dumps([dict(title=t, **more) for t in titles]))

    def key(self, said):
        return re.search(r"^Key: (\w+)$", said, re.M)[1]


class Everyday(Base):
    def test_from_add_to_done(self):
        self.add("Tóm tắt chương 3", goal="Một trang.\n\n# not a heading\n## 9. nor this", read=["Notes/Chương 3.md"])
        said = self.run_desk("next")
        for part in ("TASK 1. Tóm tắt chương 3", "Một trang.", "# not a heading\n## 9. nor this", "Notes/Chương 3.md"):
            self.assertIn(part, said)
        key = self.key(said)
        self.run_desk("save", key, given="Half done.\nNext: page 2")
        self.run_desk("save", key, given="Page 2 done too")
        self.run_desk("done", key, given="One page, Files/0001 tom tat.md")
        self.assertEqual(self.desk().tasks, [])
        main, earlier = self.names("Done")[::-1] if "earlier" in self.names("Done")[1] else self.names("Done")
        both = self.text("Done/" + main) + self.text("Done/" + earlier)
        for part in ("Half done.", "Page 2 done too", "One page", "Một trang."):
            self.assertIn(part, both)
        self.assertIn("No task is free", self.run_desk("next", ok=False))

    def test_handover_to_the_next_chat(self):
        self.add("Long job")
        key = self.key(self.run_desk("next"))
        self.run_desk("save", key, given="A is done. Next: B")
        said = self.run_desk("carry-on")
        self.assertIn("A is done. Next: B", said)
        # the old chat wakes up again and may not save over the new one
        before = self.text()
        self.assertIn("holds no task", self.run_desk("save", key, given="old", ok=False))
        self.assertIn("holds no task", self.run_desk("done", key, given="old", ok=False))
        self.assertEqual(before, self.text())
        self.run_desk("done", self.key(said), given="B done")

    def test_stopped_without_a_note(self):
        self.add("One", "Two")
        self.run_desk("next")
        self.assertIn("TASK 2", self.run_desk("next"))
        self.time += timedelta(hours=3, minutes=1)
        said = self.run_desk("next")                # the oldest stopped one comes first
        self.assertIn("TASK 1", said)
        self.assertIn("left no note", said)
        self.assertIn("last at 2027-01-01 09:00, now it is 12:01", said)

    def test_two_in_work_asks_which(self):
        self.add("One", "Two")
        self.run_desk("next")
        self.run_desk("next")
        said = self.run_desk("carry-on", ok=False)
        self.assertIn("1. One", said)
        self.assertIn("2. Two", said)
        self.assertIn("TASK 2", self.run_desk("carry-on", "2"))

    def test_task_in_work_is_not_taken_by_number(self):
        self.add("One")
        self.run_desk("next")
        self.assertIn("carry-on 1", self.run_desk("next", "1", ok=False))

    def test_question_for_the_user(self):
        self.add("One", "Two")
        key = self.key(self.run_desk("next"))
        self.run_desk("save", key, "--wait", "Blue or green?", given="Both are ready")
        said = self.run_desk("next")
        self.assertIn("TASK 2", said)
        self.assertIn("Blue or green?", said)
        self.assertIn("waits for the user: Blue or green?", self.run_desk("board"))
        said = self.run_desk("next", "1")
        self.assertIn("answer to: Blue or green?", said)
        self.assertIn("Both are ready", said)

    def test_same_chat_goes_on_after_the_answer(self):
        self.add("One")
        key = self.key(self.run_desk("next"))
        self.run_desk("save", key, "--wait", "Sure?", given="x")
        self.run_desk("done", key, given="yes, done")
        self.assertEqual(self.desk().tasks, [])

    def test_answer_given_to_any_chat(self):
        self.add("One", goal="a cover")
        self.run_desk("tell", "1", given="in blue")
        said = self.run_desk("next")
        self.assertIn("goes before anything below: in blue\na cover", said)
        self.assertIn("working on task 1", self.run_desk("tell", "1", given="x", ok=False))
        self.run_desk("save", self.key(said), "--wait", "Dark or light?", given="draft ready")
        self.run_desk("tell", "1", given="dark " * 300)
        said = self.run_desk("next")
        self.assertIn("(asked: Dark or light?), goes before anything below: dark", said)
        self.assertIn("draft ready", said)

    def test_after(self):
        self.run_desk("add", given=json.dumps([{"title": "A"}, {"title": "B", "after": "above"}]))
        key = self.key(self.run_desk("next"))
        self.assertIn("(after 1)", self.run_desk("next", ok=False))
        self.run_desk("done", key, given="A's result")
        said = self.run_desk("next")
        self.assertIn("TASK 2", said)
        path = re.search(r"Read first: (Done/.+\.md)", said)[1]
        self.assertIn("A's result", self.text(path))

    def test_first_drop_release(self):
        self.add("One", "Two", "Three")
        self.run_desk("first", "3")
        said = self.run_desk("next")
        self.assertIn("TASK 3", said)
        self.run_desk("save", self.key(said), "--release", given="not now")
        self.run_desk("drop", "3")
        self.assertIn("not now", self.text("Done/" + self.names("Done")[0]))
        self.assertIn("TASK 1", self.run_desk("next"))


class Limits(Base):
    def test_everything_too_long_at_once(self):
        long = "từ dài " * 3000
        self.run_desk("add", given=json.dumps([{"title": long, "goal": long, "read": [long[:900]] * 9}] * 40))
        key = self.key(self.run_desk("next"))
        self.run_desk("save", key, "--wait", long, given=long)
        for other in range(2, 20):
            self.run_desk("save", self.key(self.run_desk("next", str(other))), "--wait", long, given=long)
        said = self.run_desk("next", "1")
        self.assertIn("Others: 21 open", said)      # the last line is still there: nothing was cut off
        self.run_desk("board")
        whole = "".join(self.text("Files/" + n) for n in self.names("Files"))
        self.assertGreaterEqual(whole.count("từ dài"), 40 * 3000)
        self.run_desk("done", self.key(said), given=long)
        for name in self.names("Done"):
            if "earlier" not in name:
                self.assertLess(len(self.text("Done/" + name)), 4300)

    def test_forty_open_tasks_at_most(self):
        self.add(*[f"T{n}" for n in range(40)])
        before = self.text()
        self.assertIn("40", self.run_desk("add", given='{"title":"x"}', ok=False))
        self.assertEqual(before, self.text())
        seen = "".join(self.run_desk("board", page) for page in ("", "2", "3", "4"))
        self.assertIn("40 tasks, page 4 of 4", seen)
        self.assertEqual(len(set(re.findall(r"^(\d+)\. ", seen, re.M))), 40)

    def test_hand_written_giant_is_cut_on_screen(self):
        self.write(START.replace("## Done", "## 1. " + "T" * 500 + "\n\nstate: open\nread: " + "r" * 9000 +
                                 "\n\n### Goal\n\n" + "> word word\n" * 3000 + "\n### Note\n\n" +
                                 "> note note\n" * 3000 + "\n## Done"))
        said = self.run_desk("next")
        self.assertIn("The rest is in Desk.md", said)
        self.assertIn("Others: 0 open", said)
        self.assertEqual(self.text().count("> word word"), 3000)

    def test_flat_after_a_thousand(self):
        sizes = []
        desk = tool.Desk.read(START)
        call = dict(wait="", release=False, given="")
        for n in range(1, 1003):
            tool.run(desk, dict(call, name="add", target="", stamp=f"a{n}",
                                given=json.dumps({"title": f"Task {n:04d}", "goal": "g" * 300})), self.time)
            said = tool.run(desk, dict(call, name="next", target="", stamp=f"k{n}"), self.time)
            if n in (1, 11, 101, 1001):
                sizes.append((len(said), len(desk.text())))
            tool.run(desk, dict(call, name="done", target=f"k{n}", stamp=f"d{n}", given="fine"), self.time)
        self.assertLess(max(s[0] for s in sizes) - min(s[0] for s in sizes), 10)
        self.assertLess(sizes[3][1] - sizes[0][1], 400)


class HandEdits(Base):
    def test_windows_endings_and_marker(self):
        self.write("\ufeff" + START.replace("## Done", "## 7. Viết tay\n\n### Goal\n\n> x\n\n## Done")
                   .replace("\n", "\r\n"))
        self.assertIn("TASK 7. Viết tay", self.run_desk("next"))
        self.assertEqual(self.desk().next_number, 8)

    def test_what_is_not_understood_is_never_written_over(self):
        good = START.replace("## Done", "## 1. A\n\nstate: open\n\n## Done")
        for bad in (good.replace("state: open", "state: opne"), good.replace("## 1. A", "## A"),
                    good.replace("state: open", "hello there"), good.replace("## 1. A", "### Goal"),
                    good + "\n> loose", "", good.replace("revision: 0", "revision: x"),
                    good.replace("state: open", "state: open\nafter: one"),
                    good.replace("## Done", "## 1. Again\n\n## Done")):
            self.write(bad)
            self.assertIn("Nothing was changed", self.run_desk("next", ok=False), bad)
            self.assertEqual(self.text(), bad)

    def test_not_utf8(self):
        self.write(START + "- é", "latin-1")
        self.assertIn("UTF-8", self.run_desk("next", ok=False))

    def test_wrong_calls(self):
        self.add("One")
        for args, given in ((("next", "one"), ""), (("save",), "x"), (("done", "zzzzz"), "x"), (("drop",), ""),
                            (("carry-on", "99"), ""), (("add",), "not json"), (("add",), "[]"),
                            (("add",), '{"goal":"x"}'), (("add",), '{"title":"x","after":9}'),
                            (("add",), '{"title":"x","after":"above"}')):
            before = self.text()
            self.run_desk(*args, given=given, ok=False)
            self.assertEqual(before, self.text(), args)
        key = self.key(self.run_desk("next"))
        self.assertIn("empty", self.run_desk("save", key, given="  ", ok=False))
        self.assertIn("empty", self.run_desk("done", key, ok=False))

    def test_any_text_survives(self):
        rng = random.Random(7)
        pieces = ["# x", "## 3. y", "> q", ">", "", "state: open", "### Note", "- z", "Đường", "`a`", "\\", "  in"]
        for _ in range(300):
            text = tool.clean("\n".join(rng.choices(pieces, k=rng.randint(1, 9))))
            desk = tool.Desk.read(START)
            desk.tasks.append({"number": 1, "title": "T", "state": "open", "key": "", "saved": "", "after": [],
                               "read": [], "waits for": "", "goal": text, "note": text, "earlier": text})
            back = tool.Desk.read(desk.text())
            want = [l.rstrip() for l in text.split("\n")]
            for name in ("goal", "note", "earlier"):
                self.assertEqual([l.rstrip() for l in back.tasks[0][name].split("\n")] if text else [""], want)


class Chat:
    """One chat with its own sandbox, working on copies as the desktop app has it."""

    def __init__(self, test, name):
        self.test = test
        self.up = os.path.join(test.temp.name, name, "up")
        self.out = os.path.join(test.temp.name, name, "out")
        self.device = Device(test.home, self.up)

    def stage(self):
        self.modified = self.device.stage("Desk.md")

    def run(self, *args, given="", ok=True):
        return self.test.run_desk(*args, given=given, ok=ok, place=["--staged", self.up, "--out", self.out])

    def put_back(self):
        files = []
        for base, _, names in os.walk(self.out):
            for name in names:
                path = os.path.join(base, name)
                short = os.path.relpath(path, self.out).replace(os.sep, "/")
                files.append((short, path, self.modified if short == "Desk.md" else None))
        self.device.commit(files)

    def do(self, *args, given=""):
        self.stage()
        said = self.run(*args, given=given)
        self.put_back()
        return said


class Copies(Base):
    def test_whole_life(self):
        chat = Chat(self, "a")
        chat.do("add", given='{"title":"A","goal":"g"}')
        key = self.key(chat.do("next"))
        chat.do("save", key, given="one")
        said = chat.do("done", key, given="two")
        self.assertIn("new file Done/0001 A", said)
        self.assertTrue(said.rstrip().endswith("Desk.md"))
        self.assertEqual(len(self.names("Done")), 1)

    def test_two_chats_never_get_the_same_task(self):
        self.add("One", "Two")
        a, b = Chat(self, "a"), Chat(self, "b")
        a.stage(), b.stage()
        self.assertIn("TASK 1", a.run("next"))
        self.assertIn("TASK 1", b.run("next"))
        b.put_back()
        with self.assertRaises(Refused):
            a.put_back()
        a.stage()
        said = a.run("again")
        self.assertIn("Another chat got task 1 first. Forget it", said)
        self.assertIn("TASK 2", said)
        a.put_back()
        self.assertEqual([t["state"] for t in self.desk().tasks], ["working"] * 2)
        self.assertEqual(len({t["key"] for t in self.desk().tasks}), 2)

    def test_refused_carry_on_keeps_its_task(self):
        self.add("One", "Two")
        self.run_desk("next")
        a, b, c = (Chat(self, n) for n in "abc")
        a.stage(), c.stage()
        self.assertIn("TASK 1", a.run("carry-on"))
        c.run("carry-on")
        b.do("next")
        with self.assertRaises(Refused):
            a.put_back()
        a.stage()
        self.assertIn("Same task as before.\nTASK 1", a.run("again"))     # not a question, although two are in work now
        a.put_back()
        c.stage()
        self.assertIn("took task 1 over first", c.run("again", ok=False))

    def test_refused_done_is_repeated(self):
        self.add("One", "Two")
        a, b = Chat(self, "a"), Chat(self, "b")
        key = self.key(a.do("next"))
        a.stage()
        a.run("done", key, given="finished")
        b.do("next")
        with self.assertRaises(Refused):
            a.put_back()
        self.assertEqual(self.names("Done"), [])
        a.stage()
        a.run("again")
        a.put_back()
        self.assertEqual([t["number"] for t in self.desk().tasks], [2])
        self.assertEqual(len(self.names("Done")), 1)

    def test_chat_works_on_an_old_copy(self):
        self.add("One")
        a = Chat(self, "a")
        key = self.key(a.do("next"))
        a.run("save", key, given="saved on the old copy")   # no fresh copy first
        with self.assertRaises(Refused):
            a.put_back()
        a.stage()
        a.run("again")
        a.put_back()
        self.assertEqual(self.desk().tasks[0]["note"], "saved on the old copy")
        a.stage()
        self.assertIn("Everything had arrived", a.run("again"))

    def test_lost_race_noticed_late(self):
        self.add("One", "Two")
        a, b = Chat(self, "a"), Chat(self, "b")
        a.stage()
        key = self.key(a.run("next"))                       # never put back
        b.do("next")
        a.run("save", key, given="work on task one")
        a.stage()
        before = self.text()
        self.assertIn("Another chat got task 1 first", a.run("again", ok=False))
        self.assertEqual(before, self.text())
        self.assertIn("TASK 2", a.do("next"))

    def test_nothing_staged(self):
        a = Chat(self, "a")
        self.assertIn("Copy Desk.md", a.run("next", ok=False))

    def test_many_chats_in_random_order(self):
        rng = random.Random(3)
        self.add(*[f"T{n}" for n in range(12)])
        chats = [Chat(self, f"c{n}") for n in range(4)]
        held, finished, refused = {}, [], 0
        for _ in range(400):
            if len(finished) == 12:
                break
            group = rng.sample(chats, 2)
            plans = []
            for chat in group:
                chat.stage()
                if chat in held:
                    number, key, saved = held[chat]
                    plan = "save" if not saved else "done"
                    chat.run(plan, key, given=f"{plan} {number}")
                else:
                    said = chat.run("next", ok=None)
                    if "TASK" not in said:
                        continue
                    plan = "next"
                    held[chat] = None
                plans.append((chat, plan))
            for chat, plan in plans:
                try:
                    chat.put_back()
                except Refused:
                    refused += 1
                    chat.stage()
                    said = chat.run("again", ok=None)
                    if plan == "next" and "TASK" not in said:
                        del held[chat]
                        continue
                    chat.put_back()
                if plan == "next":
                    board = self.desk()
                    key = board.stamps[-1]
                    held[chat] = (board.held(key)["number"], key, False)
                elif plan == "save":
                    held[chat] = held[chat][:2] + (True,)
                else:
                    finished.append(held.pop(chat)[0])
        self.assertEqual(sorted(finished), list(range(1, 13)))
        self.assertGreater(refused, 10)
        for name in self.names("Done"):
            number = int(name[:4])
            self.assertIn(f"done {number}\n", self.text("Done/" + name))
            self.assertIn(f"save {number}\n", self.text("Done/" + name))


class AtOnce(Base):
    def test_twelve_programs_at_the_same_moment(self):
        self.add(*[f"T{n}" for n in range(12)])
        running = [subprocess.Popen([sys.executable, "-B", SCRIPT, "next", "--folder", self.home],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(12)]
        said = [p.communicate()[0].decode("utf-8") for p in running]
        self.assertEqual(sorted(int(re.search(r"TASK (\d+)", s)[1]) for s in said), list(range(1, 13)))

    def test_killed_halfway_leaves_a_whole_desk(self):
        self.add(*[f"T{n}" for n in range(20)])
        for n in range(15):
            p = subprocess.Popen([sys.executable, "-B", SCRIPT, "next", "--folder", self.home],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                p.wait(0.02 + n * 0.01)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            self.assertEqual(len(self.desk().tasks), 20)
        self.run_desk("board")


class Packed(unittest.TestCase):
    def test_skill_rules(self):
        with open(os.path.join(ROOT, "skill", "shared-desk", "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        head = re.match(r"---\nname: ([a-z0-9-]+)\ndescription: (.+)\n---\n", text)
        self.assertEqual(head[1], "shared-desk")
        self.assertLessEqual(len(head[2]), 1024)
        self.assertLess(len(text), 4600)

    def test_starting_desk_is_readable(self):
        with open(os.path.join(ROOT, "Claude desk", "Desk.md"), encoding="utf-8") as f:
            self.assertEqual(tool.Desk.read(f.read()).tasks, [])


if __name__ == "__main__":
    unittest.main()
