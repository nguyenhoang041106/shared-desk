# Shared desk: the guide

A small task board that your Claude chats share. You open any new chat, say "next task", and it takes one task, does it, and writes down where things stand. The next chat carries on from there, so you explain nothing twice. It works in the normal Claude desktop app, with no terminal.

## What you say

| You say | What happens |
|---|---|
| **Put this on the desk:** and then anything, as messy as you like | The chat turns it into tasks and asks about what you left open |
| **Next task** | A chat takes one free task and does it. Work that stopped for three hours or more comes first |
| **Carry on** | A new chat takes over at once from one that stopped, for example at a usage limit |

Everything else is ordinary speech: "what is on the desk?", "the cover: make it blue", "do the quiz first", "take number 12 off".

## Set it up, once

1. Copy the folder **Claude desk** from this ZIP into your **Documents** folder. Beside your Second Brain, not inside it.
2. In the Claude app, open **Settings > Capabilities** and check that code execution and file creation is on.
3. Open **Plugins** in the sidebar, then **Add > Upload plugin**, and choose **shared-desk-skill.zip** as it is, without extracting it. In an older layout this is **Customize > Skills > + > Create skill > Upload a skill**.
4. Open a new chat and say: "Put this on the desk: write a five-line poem about rain." When Claude asks for access to the folder, allow it. Then open a second new chat and say "Next task".

The computer has to be on and the Claude app open, because the desk is a folder on your computer.

## Where things are

- **Claude desk\Files** holds what the chats made, with the task number in front.
- **Claude desk\Done** holds one short note for each finished task. Nothing is thrown away.
- **Claude desk\Desk.md** is the board. You can read it. If you change it by hand, keep its form; a chat that does not understand a line says so and changes nothing.

## What it costs to read

A chat reads the skill and one task. That is about 5,000 characters, and it was the same after 10, 100 and 1,000 finished tasks. The program cuts its own answer at 4,000 characters, so the two together can never pass about 8,200. As tokens that is roughly 1,500 usually and up to 3,500. These two are estimates.

Two things cost extra: the work itself, and your own instructions, which tell Claude to open `CLAUDE.md`, `index.md` and `Due.md` for your projects. If you want desk chats to skip that, add this line to your instructions: "For tasks from the shared desk, read only the notes the task names."

## Good to know

- **Two chats at once** are fine. They get different tasks. If both write in the same moment, the second is refused and tries again by itself.
- **Why beside the vault:** Obsidian would show every task as a note, and your vault's checks and save points would have to deal with files that change all day. The desk keeps work in progress. Your vault keeps what you know, and `Due.md` keeps your dates.
- **Forty open tasks** at most. After that the chat asks you to finish or drop some.
- A task never counts as your permission to send, pay, delete or publish. The chat still asks you.
- **Remove it:** delete the skill in Plugins, and the folder when you no longer want its files.
