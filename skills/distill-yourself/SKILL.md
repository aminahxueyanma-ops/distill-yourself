---
name: distill-yourself
description: Walks someone who is leaving a role or handing over projects through the whole handover with AI - list the to-dos, draft the handover map, separate personal from company material, hand over the AI part (conversations, memory, skills, AI-made documents, a knowledge plugin colleagues can ask), then check against live systems and close out. Use for "离职交接", "交接怎么做", "把我的 AI 交接出去", "把我的资料做成知识库", "distill myself", "handover", "hand over my Claude setup", "make my docs into a plugin".
---

# Distill yourself: hand over your work, including the AI part

The goal: after the user leaves, colleagues can keep the work going and get answers about the user's projects without finding them. Most handovers stop at documents. This one also hands over what lives in the user's AI: the context in their conversations, their memory files, their skills and tools, the documents AI made for them, and their project knowledge as a plugin colleagues can ask.

Work through the five phases in order. Finish each phase with the user before starting the next. Reply in the user's language. Ask one question at a time. The user decides; you find, sort, draft and check.

The build script is `scripts/build_kb.py` in this plugin's folder. Locate it with Glob `**/distill-yourself/scripts/build_kb.py` if the relative path does not resolve. It needs Python 3.9+; for Office and PDF files: `pip install python-docx openpyxl python-pptx pymupdf pillow`.

## Phase 1 - List the to-dos

Do not start writing the handover document yet. First find out what has to be decided.

1. Ask for: the last working day, who receives the handover, and any existing handover draft.
2. Look through the user's materials (folders, task system, wiki, their draft) and list every project and open thread.
3. Turn it into a numbered list of questions only the user can answer: where materials go, who takes which project, what is in or out of scope, what happens to accounts and keys. Give a recommendation with each question.
4. Record the answers. They are the basis for every later phase. Do not ask again about anything the user has already answered or accepted.

## Phase 2 - Draft the handover map

Use `references/handover-map-template.md`. The map says where things are, who takes what, and what is left. It is not a manual.

- One table of projects or tickets: status, next step, receiver.
- A second page or section per project: background, decisions, open items, where to start reading.
- Check every status against the live task system before writing it. Memory and old files go stale; write the date you checked.
- No local paths (`C:\`, `/Users/...`, mapped drives). Colleagues cannot open them. Use shared links.

## Phase 3 - Separate personal from company

This is the phase where mistakes are hardest to undo. Use `references/separation-checklist.md`.

1. Agree the categories that never leave (personal files, real client data, identity documents, secrets) before looking at anything else.
2. Run `python build_kb.py scan "<folder>"` to list excluded and flagged files by name. Never open, print or quote a flagged file's content.
3. Go through the rest folder by folder. For each one, state what it is, where it would go, and wait for the user to say yes. Never upload, move or share in bulk on your own judgement.
4. Look for personal material mixed into work material: preferences, personal notes, CVs, side projects, and especially the AI's own memory and notes. Move personal originals to a personal folder the user names, delete the copies, and keep a list.
5. Write a cleanup list for the remaining days (what to delete, archive or keep) and leave keys, tokens and accounts until the last day: disable first, then delete.

## Phase 4 - Hand over the AI part

Use `references/ai-handover.md`. First take stock: run `python build_kb.py ai-inventory` to list the user's Claude Code memory, instruction files, skills, plugins and session counts (names and counts only). Ask about AI-made documents and shared links in the Claude apps. Then treat each kind of asset:

| Asset | Why it cannot be handed over as is | What to do |
| --- | --- | --- |
| Conversations | Cannot be transferred; nobody will read hundreds of turns | Distill into one work note per project (`references/work-note-template.md`) plus a prompt a colleague pastes to resume the work |
| Memory files | Project facts mixed with personal preferences | Project facts go into work notes and the map; personal preferences stay behind |
| Project documents | Too many for a colleague's AI to read each time | Build a knowledge plugin colleagues install and ask (`references/knowledge-plugin.md`) |
| Skills, scripts, tools | Live in the user's own folders and stop with them | Move the versions in real use to a team repository with an owner |
| AI-made documents, prototypes, shared links | Owned by the user's account; may stop opening | List them in the map with a receiver and a date to check or copy them |

Test the plugin as a user before calling it the default. When it works, make "ask the plugin first, originals are the backup" the handover rule.

## Phase 5 - Check and close out

1. Check the map against live systems one more time: ticket status, owners, release state.
2. Reassign everything still in the user's name; leave unclaimed items marked for the team to pick up.
3. Finish what is close to done rather than leave loose ends (a ticket description, a flow, an edge case).
4. Suggest the first handover meeting starts with everyone installing the plugin and asking it one real question.
5. Last day: keys and accounts (disable, then delete), local cleanup from the Phase 3 list, check that account-bound links still open.

## Rules

- The user decides what leaves the machine and where it goes. Ask before every upload, share or delete.
- Nothing goes into the plugin that the user excluded in Phase 3. When unsure about a file, ask.
- Never print or quote secrets, credentials or personal identifiers, even while checking them.
- Do not publish, upload or share anything on the user's behalf unless they said yes to that item.
- Keep the user's local paths out of anything colleagues will read.
