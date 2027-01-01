# Shared desk

A small task board that Claude chats share, with a reading cost that does not grow.

- `GUIDE.md` in the ZIP (`docs/GUIDE.md` in the repository): set up and use, one page
- `SCHEDULED TASKS.md`: one extra page about the app's own scheduled tasks. Off unless it is set up by hand
- `Claude desk/`: the folder to copy into Documents
- `skill/shared-desk/`: the skill, packed in the ZIP as `shared-desk-skill.zip`
- `RESULT.md`: measured cost, tests, trials, limits
- `upgrade-rules.json`: empty lists, because nothing touches the vault

## How it works

`Desk.md` holds the open tasks. Chats never read it. They run `desk.py`, which reads it, makes one change and prints at most 4,000 characters. Each text has its own limit (title 70, goal 900, handover note 1,500, reading list 400, question 200); what is longer goes whole into a file and is cut on the board. A new handover note replaces the old one, and old notes and finished tasks move to `Done`. At most 40 tasks are open.

The desktop app gives a chat a copy of a file and takes the changed copy back only if the file on the computer has not changed since. That is the lock: of two chats that write at the same moment, one is refused, takes a fresh copy and runs `desk.py again`, which repeats its last changes there. Each taken task has a key, so a chat whose task was taken over cannot save over the new one.

Needs Python 3.8 or newer in the chat's own sandbox, no packages. It starts nothing in the background, calls no AI and sends nothing.

## Tests

    python tests/test_desk.py
    python tests/measure.py
    python tests/build.py

MIT licence.
