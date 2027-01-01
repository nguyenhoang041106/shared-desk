"""What a chat reads at its start, after made-up use. Prints a Markdown table."""
import json
import os
import random
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "skill", "shared-desk", "scripts"))
import desk as tool                                                  # noqa: E402

with open(os.path.join(ROOT, "skill", "shared-desk", "SKILL.md"), encoding="utf-8") as f:
    SKILL = len(f.read())
WORDS = ("van khí nén tổng kết chương báo cáo bảng số liệu so sánh kết quả thí nghiệm the report needs a "
         "short table with every value and its unit next step check page two against the source").split()


def words(rng, size):
    text = ""
    while len(text) < size:
        text += rng.choice(WORDS) + " "
    return text[:size].strip()


def call(name, stamp, target="", given="", wait=""):
    return dict(name=name, target=target, given=given, wait=wait, release=False, stamp=stamp)


def use(finished, rng, full):
    """Open tasks stay between 5 and 15, notes are long, now and then a task waits for an answer."""
    desk, moment = tool.Desk.read("# Claude desk\n"), datetime(2027, 1, 1, 9)
    files = done = count = 0
    while done < finished:
        count += 1
        moment += timedelta(minutes=37)
        if len(desk.tasks) < 5 or (len(desk.tasks) < 15 and rng.random() < .3):
            tool.run(desk, call("add", f"a{count}", given=json.dumps([
                {"title": words(rng, rng.randint(20, 70)), "goal": words(rng, rng.randint(100, 900)),
                 "read": [words(rng, 40) + ".md"]}])), moment)
        waiting = [t for t in desk.tasks if t["state"] == "waiting"]
        if len(waiting) > 2:
            tool.run(desk, call("tell", f"t{count}", str(waiting[0]["number"]), words(rng, 80)), moment)
        try:
            tool.run(desk, call("next", f"k{count}"), moment)
        except tool.Problem:
            continue
        for n in range(rng.randint(1, 4)):
            tool.run(desk, call("save", f"s{count}x{n}", f"k{count}", words(rng, rng.randint(300, 1500))), moment)
        if rng.random() < .1:
            tool.run(desk, call("save", f"w{count}", f"k{count}", words(rng, 900), words(rng, 120)), moment)
        else:
            tool.run(desk, call("done", f"d{count}", f"k{count}", words(rng, 400)), moment)
            done += 1
        files += len(desk.files)
        desk.files = {}
    while len(desk.tasks) < 10:                 # the same ten or so open tasks in every row
        count += 1
        tool.run(desk, call("add", f"a{count}", given=json.dumps(
            {"title": words(rng, rng.randint(20, 70)), "goal": words(rng, rng.randint(100, 900)),
             "read": words(rng, 40) + ".md"})), moment)
    if full:                                    # fill every limit
        while len(desk.tasks) < tool.OPEN_TASKS:
            tool.run(desk, call("add", "f" + str(len(desk.tasks)), given=json.dumps(
                {"title": words(rng, 400), "goal": words(rng, 5000), "read": [words(rng, 90)] * 9})), moment)
        desk.tasks = [t for t in desk.tasks if t["state"] == "open"]
        tool.run(desk, call("next", "zzz"), moment)
        tool.run(desk, call("save", "zzy", "zzz", words(rng, 5000), words(rng, 900)), moment)
        said = tool.run(desk, call("next", "zzx", str(desk.held("zzz")["number"])), moment)
    else:
        said = tool.run(desk, call("next", "zzz"), moment)
    return len(tool.shorten(said, tool.OUTPUT)), len(tool.board(desk, moment)), len(desk.text()), files


def table():
    rows = ["| Finished tasks | Skill | Task as shown by \"next\" | Together | Board, if asked for | "
            "Desk.md on disk (not read) | Files filed away |", "|---|---|---|---|---|---|---|"]
    for finished in (0, 10, 100, 1000):
        # the average of 20 made-up histories; the last two columns from the same runs
        runs = [use(finished, random.Random(seed), False) for seed in range(20 if finished < 1000 else 5)]
        mean = [round(sum(c) / len(c)) for c in zip(*runs)]
        rows.append(f"| {finished:,} | {SKILL:,} | {mean[0]:,} | {SKILL + mean[0]:,} | {mean[1]:,} | "
                    f"{mean[2]:,} | {mean[3]:,} |")
    worst = max(use(1000, random.Random(seed), True) for seed in range(3))
    rows.append(f"| 1,000, every limit full | {SKILL:,} | {worst[0]:,} | {SKILL + worst[0]:,} | {worst[1]:,} | "
                f"{worst[2]:,} | {worst[3]:,} |")
    rows.append(f"| Limit in the program | {SKILL:,} | {tool.OUTPUT:,} | {SKILL + tool.OUTPUT:,} | | | |")
    return "\n".join(rows)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(table())
