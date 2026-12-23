# Distill Yourself: leaving your job? Don't forget your AI

[中文](README.md)

Everyone knows how to hand over files: make a folder, write a doc, hold a few meetings.

But if you've spent the last year or two working with AI, there's a big chunk you won't know how to hand over:

- hundreds of conversations that show how every decision was reached;
- your AI's memory, full of project context, your habits, and maybe some personal details that shouldn't stay;
- skills and scripts you wrote that your team now uses every day;
- documents, prototypes and shared links your AI made, all tied to your account.

When you leave, all of that stops working. A colleague opens a new chat, and their AI knows nothing. They start from zero.

Distill Yourself is a Claude plugin that walks you through the whole handover, **including the AI part**.

## Handing over the AI part

| What you have | What to do with it |
|---|---|
| Conversations | Don't transfer them. Distill them into a work note per project, plus a short "pick-up prompt". A colleague gives both to their own AI and carries on where you stopped. |
| AI memory | Pull it apart. Project facts go into the work notes. Personal preferences and private details stay with you, or get deleted. |
| Project documents | Turn them into a knowledge plugin. Colleagues install it and ask "why did we decide this?", and get the answer plus where the original lives. |
| Your skills and scripts | If people still use them, move them to a team repo and give them an owner. |
| AI-made docs, prototypes, links | Make a list. Before you go, open each one and check it still works for someone who isn't you. |

Not sure how much you've built up? The plugin ships a script that counts it for you: memory files, skills, conversations. It reads names and counts only, never content.

## The whole handover, in five steps

The AI digs through material, sorts it, drafts and double-checks. You make every call.

1. **Make a list before you write anything.** The AI reads through your material and pulls out the questions only you can answer: where things go, who takes which project, what happens to keys. Each comes with a suggestion. You decide, and everything after follows.
2. **Write the handover doc.** Treat it as a map: where things are, who owns them now, what's unfinished. Check every status against your task tracker, because your AI's memory may be out of date.
3. **Separate personal from work.** This is where things go wrong.
   - Agree first on what never leaves: personal files, real client data, ID documents, secrets.
   - Go through everything else folder by folder. Nothing is uploaded until you say so.
   - Pick out personal content mixed into work material, especially in your AI's memory. Move the originals to your own folder and delete the copies.
   - Leave keys until your last day: disable first, then delete.
4. **Hand over the AI.** That's the table above.
5. **Tie up loose ends.**
   - Reassign every ticket in your name.
   - Finish anything that's nearly done. Don't leave someone half a job.
   - At the first handover meeting, have everyone install the plugin and ask it one real question.
   - On your last day, clear your keys and clean up your machine.

I worked this out with Claude while handing over my own job. The hardest part wasn't the files, it was everything inside the AI. So I turned the process into a plugin.

## Install

**Claude Code**: run these one at a time. Press Enter on the first and let it finish before typing the second.

```
/plugin marketplace add aminahxueyanma-ops/distill-yourself
```

```
/plugin install distill-yourself@distill-yourself
```

**Claude desktop / web**: download this repo as a zip, then choose Upload a plugin on the Plugins page.

Then just tell Claude "I'm leaving, help me with the handover" and it starts at step one.

The script needs Python 3.9+. If your material includes Office or PDF files: `pip install -r scripts/requirements.txt`.

## Using the script

```
python scripts/build_kb.py ai-inventory --root "<work folder>"   # count your AI assets: names and numbers only
python scripts/build_kb.py scan "<docs folder>"                  # what to exclude, what looks like a secret (never prints content)
python scripts/build_kb.py build "<docs folder>" --name alex-projects-knowledge --owner "Alex" \
  --source-label "Shared drive: Team/Handover" --notes-dir work-notes
python scripts/build_kb.py pack alex-projects-knowledge          # after filling the TODOs in index.md
```

Want to try it first? There's a fictional sample in `examples/demo-source`.

## A few warnings

- The knowledge plugin is a snapshot of the day you leave. After that, your tracker, specs and code are the source of truth.
- Masking and secret detection are pattern-based. They will miss things and flag things wrongly. A person must check the personal-vs-work step, and your company's data rules come first.
- Before sharing, make sure you're allowed to share the material with your team.

## License

MIT
