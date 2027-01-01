# Extra page: let the app start a desk task by itself

This is off. The desk never needs it, and nothing here happens until you set it up. Checked against Claude's help pages on 1 January 2027; not tried with the desk.

**What it is.** The Claude app can start a chat for you at set times. Such a run is a new chat that takes one task from the desk, like you saying "next task".

**What it costs.** Each run uses your plan's usage like any other chat, also when the desk has no free task. Claude's pages give no figure for it. So start with a run that you press yourself.

## Set it up

1. In the Claude app, open **Scheduled** in the left sidebar, then **New task > Set up manually**.
2. Name: **Desk**. Folder: **Documents\Claude desk**. Choosing a folder turns on **Require this computer**.
3. Prompt:

   > Use the shared-desk skill: next task. Do that one task only. If you need my answer, save the question on the desk and stop. Do not send, buy, delete or publish anything.

4. Approval mode: **Manual** at first, so that it asks you before it acts.
5. Frequency: **Manually**. Save, run it once from the Scheduled page, and read what it did.
6. Happy with it? Change the frequency to weekdays and pick an hour when the computer is on.

## Before you rely on it

- A run with a folder happens only while the computer is awake and the Claude app is open.
- It reaches the desk folder. Whether it can also open a note in your vault is not known. Keep to tasks that need none, or try one first.
- In the automatic mode, a run can change files in that folder without asking; deleting still asks.
- Claude's own advice: no scheduled tasks for private files, messages or purchases.
- **Turn it off:** pause or delete it on the Scheduled page. Deleting it may also delete the chats it started, so move anything you need first. Files on the desk stay.

Sources: claude.com/docs/cowork/scheduled-tasks and support.claude.com/en/articles/13854387.
