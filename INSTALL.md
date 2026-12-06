# Installing llm-wiki-ytplus (for the AI agent doing it)

The user gave you this page to install the skill and set up their wiki. Follow it in order. Talk to
the user in their language and their words: most are not developers, so no git, SSH, branch or push
unless they use those words first.

## 1. Install the skill

Needs Python 3.8+ (`python3 --version`; on Windows `py -3 --version`) and git. Missing one → tell the
user what to install and stop there.

```bash
git clone --depth 1 https://github.com/xtianowner/llm-wiki-ytplus.git "<a temporary folder>/llm-wiki-ytplus"
python3 "<a temporary folder>/llm-wiki-ytplus/install.py"
```

The installer copies the skill into every agent tool it finds (Claude Code, Codex, Hermes) and prints
where. `--help` lists the options. Later updates: `wiki-tool.py update`, or rerun the installer.

## 2. Offer the recommended skills

`references/recommended-skills.md` lists other skills we tested and found worth adding next to a
wiki (for example the official Douyin CLI, which brings in the user's own video transcripts). Say in
one or two lines what each one is for and what it touches; install only the ones the user wants:
`python3 install.py --with <name>`.

## 3. Set up the wiki

The skill takes over from here: tell the user it is installed, then follow its `SKILL.md`.

- **They already have a wiki** (made on another computer): clone it to `~/wiki-<name>` and run
  `python3 <skill>/scripts/wiki-tool.py --wiki ~/wiki-<name> register`.
- **A new wiki:** run the interview in `references/init-interview.md`. The wiki goes in
  `~/wiki-<name>` in the user's home, never in your session, temp or output folder.

`init` and `register` print which tools' always-loaded instruction files now point at the wiki
(Claude Code, Codex, Gemini CLI are detected). **If the tool you are running in is not among them,
this part is yours, not the user's.** The goal: every later session of your tool knows where the wiki
is, looks there before answering about the user's people and projects, and reads the start pages.
You know your own tool: find what it loads in every session (an instruction file, a rules folder,
its memory, a persona file), check nothing overrides it, and put the pointer there —
`register --agent-file <path>` for a file, `register --print` for the text otherwise. If the usual
way does not fit your tool, choose the one that does and tell the user in one sentence what you did.
Ask the user to do something only when your tool gives you no way to do it yourself. Then check your
own work: read back what you wrote, and if you can start a fresh session, ask it where the wiki is.

A skill loads only in new sessions, so a tool already open may not see it until the user starts a
new conversation; say so if it applies.

## 4. Tell the user

End with the five-line plain report in `references/init-interview.md` § Telling the user: where the
wiki is online and on this computer, what to say from now on, how to use it on another computer.
Add a line for each recommended skill installed and its next step (e.g. "log in to Douyin").
