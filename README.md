# Study Coach

Ask **“What do I need to study today?”** in ChatGPT. Study Coach finds relevant class notes in an existing Obsidian vault, works backward from upcoming tests and starts with one question. A fresh chat can pick up where you left off.

> I have a physics test on Thursday on forces and motion. I have 20 minutes today, no time Tuesday and 30 minutes Wednesday. Help me study.

**Today · 20 minutes**

| Time | Practice |
|---|---|
| 5 min | Explain why an object can move without accelerating. |
| 10 min | Draw the forces on a cart with and without friction. |
| 5 min | Try a new situation without hints. |

**First question**
A cart rolls to the right at constant velocity. Could someone be pushing it? Explain how you know.

Write as much or as little as you need. ChatGPT responds to the reasoning in your answer. If you confuse net force with an individual force, the next question targets that distinction. Wednesday's plan includes another check before the test.

## Install

[**Download study-coach.zip**](https://github.com/chuckblake/study-coach/raw/refs/heads/master/study-coach.zip) · [Review the skill](skills/study-coach/SKILL.md) · [Try fictional class notes](examples/vault)

Use ChatGPT desktop with local file and script access, or a compatible local Codex session. Requires macOS or Linux, Python 3.9+ and time zone data. Uses the standard library. No server, API key, Obsidian plugin or running Obsidian app is required.

1. If your workspace supports skill uploads, open **Plugins → Skills → Add → Upload from your computer**. Select the skill ZIP above. The green GitHub Code button downloads the whole development repository.
2. Create a private **Study Coach** project for one student. Open their existing vault folder for local work. Give access only to the folders you intend to use. Uploading copies of class notes cannot update the local originals. Project-only memory is optional if your project supports the required tools.
3. In the project instructions, enter the text below. Replace the student alias with a nickname you will use consistently.

> Use Study Coach for study sessions. My alias is Sam. Use the existing vault opened in this workspace. Resume my saved study record at the start of each chat. Keep my class notes read-only and store all generated data under Study Coach/. If local saving fails, tell me. When I ask what to do today, show my remaining minutes and start the first question.

4. Start a chat and say **“Use Study Coach. Let's get set up.”** Choose the subject folders, private exclusions, time zone, available days and first goal. Check the subjects it finds. You can also give a test date in the first message.
5. After your first answer, start another chat in the same project and ask **“What should I do today?”** Verify that the goal and follow-up come back. Reopen the vault locally if the new chat lacks access.

**Codex alternative** · Ask the skill installer to install `skills/study-coach` from `chuckblake/study-coach`. Or extract the ZIP so that `~/.agents/skills/study-coach/SKILL.md` exists. Open the student's vault in a new local session and invoke `$study-coach`. Choose just one installation method.

## Try it safely

Copy [the fictional vault](examples/vault) to a separate writable folder outside the repository. Open the copy in a local session and try these prompts.

- “Set me up as Sam in New York. Use the Physics and English folders. I have 20 minutes Monday, 30 Wednesday and 15 Friday. The other days are full.”
- “Make a study guide from Physics notes dated December 14, 2026. Include a worked example and a question I can try myself.”
- “Give me the passage about Lena. Let me defend my reading before showing an interpretation.”
- “I only have 10 minutes left today. What should I do?”
- “What have I explained on my own? What did I still need hints for?”

## How it works

ChatGPT conducts the lesson and evaluates open responses against criteria. The [Python helper](skills/study-coach/scripts/coach.py) handles file access, searching, deadlines, time accounting and persistent evidence. Keep the same topic in one chat or start a fresh chat each day. The calendar and previous work come from the paired vault.

The main experience is in chat. Ask for **Today**, **This week**, **Progress**, a guide, a lesson, an exam or flashcards. Interactive rendering depends on the host. Standalone HTML files work offline and use a copyable message to return written answers to chat. An offline page cannot grade an essay or update your vault by itself. The student submits the answer in chat, then the coach verifies the write. Drafts are temporary. Saved pages are snapshots.

| Inside the existing vault | Contents |
|---|---|
| `Study Coach/Records.json` | Profile, availability, goals, questions, submitted answers, feedback, corrections and review evidence. The plan is calculated from this record. |
| `Study Coach/Note map.json` | Refreshable index of source paths, headings, tags, simple properties, links and file change markers. |
| `Study Coach/Materials/` | Requested private study materials and saved session snapshots. |

The helper indexes approved UTF-8 Markdown notes up to 8 MiB each. It skips hidden entries, symlinks, hard-linked files, exclusions and coach output. Dates come from a simple date property or an ISO date in the filename. The index is an outline, so ask the coach to inspect relevant sections if a keyword only occurs inside a paragraph. PDFs, scans and images are outside automatic indexing.

**Privacy.** Use a separate vault and project for each student. The alias prevents accidental mismatches and provides no authentication. Anyone with vault access can read the plain-text record. Obsidian Sync or a shared folder may replicate it. Relevant excerpts and submitted answers become part of the ChatGPT conversation. The Python helper makes no network requests. Its write boundary applies to that helper. Keep host permissions narrow and the vault out of public repositories. Use one computer at a time when syncing. The local file lock does not coordinate two computers.

## Development

```sh
python3 -B -m unittest discover -s tests -v
python3 package_skill.py
```

The tests run in temporary vaults. To inspect the local protocol, see [vault commands](skills/study-coach/references/vault.md) and [feedback guidelines](skills/study-coach/references/tutoring.md). The packaged ZIP contains only the ten listed skill files. Run the packaging script after any skill change.

The design draws on [Teach](https://github.com/mattpocock/skills), [Open Exam Skills](https://github.com/serenakeyitan/open-exam-skills), [Learn](https://github.com/duthaho/skillhub), [Guided Study](https://github.com/HueyRen/claude-code-study-skill), [Visual Explanation Engine](https://github.com/Jun0zo/visual-explanation-engine) and the [IES learning practice guide](https://ies.ed.gov/ncee/wwc/PracticeGuide/1). The review intervals are simple scheduling heuristics. They do not predict test scores.
