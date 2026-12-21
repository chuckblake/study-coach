# Study Coach

Ask **“What do I need to study today?”** in ChatGPT. Study Coach uses the notes you choose in an existing Obsidian vault and starts with one question. Study a topic at your own pace or work backward from an upcoming test. A fresh chat can pick up where you left off.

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

Use the **ChatGPT desktop app** on a Mac or a compatible local Linux workspace with file access, Python 3.9+ and time zone data. The helper uses the standard library. You can leave Obsidian closed.

1. Download [study-coach.zip](https://github.com/chuckblake/study-coach/raw/refs/heads/master/study-coach.zip). This is the installable package. [Review the skill](skills/study-coach/SKILL.md) if you like.
2. In the app, open **Plugins → Skills → Add → Upload from your computer** if available. Choose the ZIP once. If Study Coach already appears under Installed, go straight to your chat.
3. Start a private local chat with the root of your existing Obsidian vault open. The root is the main folder that contains your notes. The app needs to read the study material you choose and save to a folder called `Study Coach/` there.
4. Say **“Use Study Coach. Let’s get set up.”** Keep the conversation in this chat. No browser, server, extra plugin or custom project instructions are required for a lesson.

### Your first conversation

> **Coach** · Hi! I’m your study coach. What would you like me to call you?
>
> **You** · Sam.
>
> **Coach** · Nice to meet you, Sam. Which Obsidian vault should we use? You can give me its name or the path to its main folder.
>
> **You** · My Learning vault.
>
> **Coach** · I’ll leave your notes alone and save your plan, answers and feedback in `Study Coach/` inside that vault. Would you like to point me to a folder with your study material, or may I look through the whole vault? You can also name anything to keep private.

The coach previews filenames and folder counts inside your selection, suggests subjects, then asks about your goal and study time. You can name several folders or choose individual notes. A fixed selection stays fixed when new files arrive. Give as much as you already know in one message. No exam date is needed.

After your first answer, start a new chat with the same vault open and ask **“Use Study Coach. What should I do today?”** Give the same name if asked. Check that the question or follow-up and remaining time come back. Keep one learner per vault. If the app lacks local access, open that vault as the local workspace in the desktop app. A chat without write access can only offer unsaved practice.

**Local Codex alternative** · If your app lacks skill uploads, install `skills/study-coach` from `chuckblake/study-coach` using the Codex skill installer, or extract the release so `~/.agents/skills/study-coach/SKILL.md` exists. Open the vault locally and invoke `$study-coach`. Choose a single installation method.

## Try it safely

Copy [the fictional vault](examples/vault) to a separate writable folder outside the repository. Open the copy in a local session and try these prompts.

- “Set me up as Sam in New York. Use the Physics and English folders. I have 20 minutes Monday, 30 Wednesday and 15 Friday. The other days are full.”
- “Make a study guide from Physics notes dated December 14, 2026. Include a worked example and a question I can try myself.”
- “Give me the passage about Lena. Let me defend my reading before showing an interpretation.”
- “I only have 10 minutes left today. What should I do?”
- “What have I explained on my own? What did I still need hints for?”

## How it works

ChatGPT conducts the lesson and evaluates open responses against criteria. The [Python helper](skills/study-coach/scripts/coach.py) handles file access, searching, deadlines, time accounting and persistent evidence. Keep the same topic in one chat or start a fresh chat each day. The calendar and previous work come from the paired vault.

Study sessions stay in chat. Offline files are optional. Ask for **Today**, **This week**, **Progress**, a guide, a lesson, an exam or flashcards. Interactive rendering depends on the host. Standalone HTML files work offline and use a copyable message to return written answers to chat. An offline page cannot grade an essay or update your vault by itself. The student submits the answer in chat, then the coach verifies the write. Drafts are temporary. Saved pages are snapshots.

| Inside the existing vault | Contents |
|---|---|
| `Study Coach/Records.json` | Name, selected sources, exclusions, time zone, availability, goals, questions, submitted answers, feedback, corrections and review evidence. The plan is calculated from this record. |
| `Study Coach/Note map.json` | Refreshable index of source paths, headings, tags, simple properties, links and file change markers. |
| `Study Coach/Materials/` | Requested private study materials and saved session snapshots. |

The same rules apply to class notes, saved articles, transcripts and other Markdown. The coach tracks which sources you practiced, when you last answered a question about them and whether you had help. Indexing a note gives no credit for studying it.

The helper indexes approved UTF-8 Markdown notes up to 8 MiB each. It skips hidden entries, symlinks, hard-linked files, exclusions and coach output. Dates come from a simple date property or an ISO date in the filename. The index is an outline, so ask the coach to inspect relevant sections if a keyword only occurs inside a paragraph. PDFs, scans and images are outside automatic indexing.

**Privacy.** Use a separate vault and project for each student. A nickname helps prevent accidental mismatches. It provides no authentication. New setups include a local `.gitignore` inside `Study Coach/` to keep generated records out of ordinary Git adds. Anyone with vault access can read the plain-text record. Obsidian Sync or a shared folder may replicate it. Relevant excerpts and submitted answers become part of the ChatGPT conversation. The Python helper makes no network requests. Its write boundary applies to that helper. Keep host permissions narrow and the vault out of public repositories. Use one computer at a time when syncing. The local file lock does not coordinate two computers.

## Development

```sh
python3 -B -m unittest discover -s tests -v
python3 package_skill.py
```

The tests run in temporary vaults. For a fresh walkthrough, use a clean copy of the fictional vault and leave your existing records in place. Reinstalling the skill leaves your vault untouched. To inspect the local protocol, see [vault commands](skills/study-coach/references/vault.md) and [feedback guidelines](skills/study-coach/references/tutoring.md). The packaged ZIP contains only the ten listed skill files. Run the packaging script after any skill change.

The design draws on [Teach](https://github.com/mattpocock/skills), [Open Exam Skills](https://github.com/serenakeyitan/open-exam-skills), [Learn](https://github.com/duthaho/skillhub), [Guided Study](https://github.com/HueyRen/claude-code-study-skill), [Visual Explanation Engine](https://github.com/Jun0zo/visual-explanation-engine) and the [IES learning practice guide](https://ies.ed.gov/ncee/wwc/PracticeGuide/1). The review intervals are simple scheduling heuristics. They do not predict test scores.
