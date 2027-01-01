# Result: shared desk 1.0.0

Built and tested on 1 January 2027 with made-up data only.

## Reading cost, in characters

What a chat reads before it starts to work. Average of 20 made-up histories per row (5 for 1,000). Ten or more tasks are open in each. Same numbers on Windows.

| Finished tasks | Skill | Task as shown by "next" | Together | Board, if asked for | Desk.md on disk (not read) | Files filed away |
|---|---|---|---|---|---|---|
| 0 | 4,133 | 796 | 4,929 | 556 | 6,435 | 0 |
| 10 | 4,133 | 832 | 4,965 | 711 | 11,278 | 18 |
| 100 | 4,133 | 798 | 4,931 | 824 | 13,520 | 181 |
| 1,000 | 4,133 | 835 | 4,968 | 833 | 12,961 | 1,817 |
| 1,000, every limit full | 4,133 | 2,803 | 6,936 | 796 | 38,348 | 1,822 |
| Limit in the program | 4,133 | 4,000 | 8,133 | | | |

- As tokens: about 1,500 usually, 3,500 at most. This is an estimate (2.3 to 3.5 characters per token, Vietnamese costs more), not a measurement.
- Not in the table: the work itself, notes a task names, Claude's own instructions and tools, and a few hundred characters for each later save.
- Each change of the board is three steps for the chat: copy, run, put back.

## Tests

31 tests pass on GitHub's Windows machine (Python 3.8 and 3.13) and on Linux. Among them: everything too long at once, 1,000 finished tasks, hand edits that are not understood, Windows line endings, two chats in the same moment, a take-over, a chat that wakes up after losing its task, twelve programs at once, programs killed in the middle, and 12 tasks done by 4 chats in random order with every refusal repeated.

## Trials with fresh chats

Eight runs by fresh AI chats that knew only the skill and the desk. The app's file tools were played by a stand-in (`tests/device.py` has the same rules). Together they put four tasks on the desk and finished all four. One was refused by a planned collision, one was cut off halfway, and two pairs ran side by side.

What went wrong, and what changed:

| What happened | Change |
|---|---|
| No way to record his answer for a task nobody holds | New command `tell` |
| After a collision a chat got another task without being told | The program now says "Forget it, this is yours" or "Same task as before" |
| A refused take-over turned into an unneeded question, because another chat had started a task meanwhile | The repeat keeps the same task |
| A wish said together with "carry on" could be lost at a cut-off | The skill has it saved at once |
| An old "he has not decided" stood below his answer | His newest words come first and say that they go before the rest |
| Names of finished tasks were cut in the middle of a word | Cut between words |
| A chat asked six questions for a cover page although the task allowed a draft | The skill has open points asked when a task is added, and cheap guesses made and named |
| Chats sent the next step together with a commit that was then refused, twice | The skill says to see that it worked first. No harm was done, the refusal protects the board |

The last run used the packed skill on a desk with 1,005 finished and 28 open tasks. The chat showed the board, took the user's new fact, did the task and finished it. The program printed 1,543 characters to it in all, over four calls. It missed a way to see the other 16 open tasks and to hold back a task that waits for the user's choice; the board now has pages, and the skill says what to do. These last small changes have tests, but no further trial chat ran with them.

## Not checked

- The real Claude desktop app with this skill, and Hoàng's laptop. The stand-in copies the behaviour of the app's file tools as seen in earlier chats; the real answers may be worded differently.
- Whether the real app saves several files all together or one by one. If it does one by one, a refused save can leave a finished task's file behind; the repeat then replaces it.
- The scheduled tasks page was checked against the help pages, not tried.
- The Python tests ran on Windows; in normal use the program runs in Claude's own sandbox, not on the laptop.
- The vault test lab was not used: no file of this upgrade goes into the vault.
