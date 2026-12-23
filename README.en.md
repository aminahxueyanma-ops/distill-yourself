# Distill Yourself · Hand over your work, including the AI part

[中文](README.md)

After working with AI for a while, many people find that handing over files is easy and handing over the AI is not. Hundreds of conversations, memory files, skills you wrote, documents and prototypes AI made for you: all of it sits in your own account and on your own machine, and it stops when you leave.

This plugin splits a full handover into five phases, and Claude walks you through them. You make every call. The AI finds, sorts, drafts and checks.

## Five phases

1. **List the to-dos.** Don't start the document yet. The AI goes through your material and lists the questions only you can answer, each with a recommendation: where material goes, who takes which project, what is in scope, what happens to keys. You decide each one. Everything later follows those answers.
2. **Draft the handover map.** The handover document is only a map: where things are, who takes what, what is left. Every status is checked against the live task system, because AI memory goes stale. No local paths.
3. **Separate personal from company.** This is the riskiest phase.
   - First agree which kinds of material never leave: personal files, real client data, identity documents, secrets.
   - Go through the rest folder by folder. Nothing is uploaded until you say yes.
   - Find personal content mixed into work material, especially in the AI's memory. Move those originals to a personal folder and delete the copies.
   - Leave keys until the last day: disable first, then delete.
4. **Hand over the AI part.** Take stock of your AI assets, then handle each kind:
   - Conversations are not transferred. Distill them into a work note per project, plus a prompt that lets a colleague's AI resume where you stopped.
   - Split memory files: project facts go into the work notes, personal preferences stay behind.
   - Turn project documents into a **knowledge plugin**. Colleagues install it and get answers with the source.
   - Move the skills and scripts you use every week to a team repo, with an owner.
   - List the AI-made documents, prototypes and shared links tied to your account, and check before your last day that they still open.
5. **Check and close out.**
   - Reassign every ticket in your name.
   - Finish what is nearly done, so nothing is left hanging.
   - In the first handover meeting, everyone installs the plugin and asks it one real question.
   - On the last day, clear keys and clean up your machine.

## Install

**Claude Code**

```
/plugin marketplace add aminahxueyanma-ops/distill-yourself
/plugin install distill-yourself@distill-yourself
```

**Claude desktop / web**: download this repo as a zip and use Upload a plugin on the Plugins page.

Once installed, say "I'm leaving, help me with the handover".

The script needs Python 3.9+. For Office and PDF files: `pip install -r scripts/requirements.txt`.

## Script

```
python scripts/build_kb.py ai-inventory --root "<work folder>"   # memory, instructions, skills, plugins, sessions: names and counts only
python scripts/build_kb.py scan "<docs folder>"                  # excluded and secret-looking files, never content
python scripts/build_kb.py build "<docs folder>" --name alex-projects-knowledge --owner "Alex" \
  --source-label "Shared drive: Team/Handover" --notes-dir work-notes
python scripts/build_kb.py pack alex-projects-knowledge
```

Try it on the fictional sample in `examples/demo-source`.

## Caveats

- The knowledge plugin is a snapshot. Current behaviour and decisions live in your tracker, specs and code.
- Masking and secret detection are pattern-based and can miss or over-match. A person must review the separation phase, and company data rules come first.
- Make sure you may share the material within your team.

## License

MIT
