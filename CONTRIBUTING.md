# Contributing

Thanks for helping. Issues and pull requests are welcome in English or Chinese.

- **Bug or question**: open an issue with what you did, what you expected and what happened. Include the
  output of `python3 scripts/wiki-tool.py --version` and your agent tool (Claude Code, Codex, Hermes …).
  Never paste real secrets or personal data from your wiki — replace them with fake values.
- **Change to the skill**: keep `SKILL.md` under 5KB (details belong in `references/`), keep scripts on the
  Python standard library, and run the tests before opening a pull request:

  ```bash
  python3 -m unittest discover -s tests
  ```

- **New industry examples or extension scripts**: add them under `examples/<name>/` with fake data only,
  following `examples/personal-it`.
- **Behaviour changes**: say in the pull request how existing wikis are affected and add a `CHANGELOG.md` entry.

---

# 参与贡献

欢迎用中文或英文提 issue 和 pull request。

- **报问题、提疑问**：写清你做了什么、期望什么、实际发生了什么，附上 `python3 scripts/wiki-tool.py --version` 的输出和你用的 agent 工具。**不要贴真实的密钥或个人数据**，换成假值。
- **改 skill**：`SKILL.md` 保持在 5KB 以内（细节放 `references/`），脚本只用 Python 标准库，提交前跑一遍测试（命令见上）。
- **新的行业示例或扩展脚本**：放在 `examples/<名字>/`，只用假数据，参照 `examples/personal-it`。
- **改变已有行为的**：在 pull request 里说明对已有的库有什么影响，并在 `CHANGELOG.md` 加一条。
