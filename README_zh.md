<div align="center">

<img src="assets/xtian.jpg" alt="XTian" width="140">

# llm-wiki-ytplus

**让 AI agent 替你维护一个 markdown 知识库：既攒知识，也管你要长期跟踪的东西。**

[![License: MIT](https://img.shields.io/github/license/xtianowner/llm-wiki-ytplus)](LICENSE)
[![Release](https://img.shields.io/github/v/release/xtianowner/llm-wiki-ytplus)](https://github.com/xtianowner/llm-wiki-ytplus/releases)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-compatible-6f42c1)](https://agentskills.io)

[English](README.md) | **简体中文**

</div>

服务器、账号、手机号、案件、客户……交给 agent 记、交给 agent 管。基于 Andrej Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)，适用于 Claude Code、Codex、Hermes Agent 等支持 Agent Skills 的工具。

## 为什么做这个

我有很多台 VPS、域名、API 令牌和账号，想全部交给 agent 打理。Karpathy 的 LLM Wiki 编知识很好用，但管不了这些东西：实体页没有「IP、到期日、密钥在哪」这样的固定字段；机器换了 IP，它追加新说法，而我要的是直接改成新值；密钥写进去就散落到每一份克隆里；几个 agent 同时改，后写的会悄悄覆盖先写的。

结果每开一个新任务，都要重新跟 agent 交代一遍。于是在 Karpathy 的思路和 Hermes Agent 官方 skill 的基础上，补了一层「档案」和几条维护规矩。用下来发现这跟 VPS 无关：律所记案件、装修公司记工人，都是同一个问题，所以抽成通用的 skill 开源出来。

## 特性

- **原版思路全部保留**：资料只读、wiki 由 agent 维护；导入、查询、体检；目录和日志；好的回答存回 wiki。[逐条对照](references/karpathy-pattern.md)
- **档案**：按你说出的类别分组，每类一份字段样板；事实变了直接替换，旧值留一行变更记录
- **敏感信息三档**：明文、打码（`138****1234`）、只写存放位置；体检扫描，git 钩子拦截
- **多机多 agent**：一个中心仓库，写前先拉；日志自动合并不冲突
- **开工成本低**：查询只读 3KB 的目录，修改再加 3KB 的规则
- **你看得懂**：每个库自带一份《使用说明》，每次写入都告诉你记在哪

## 快速开始

需要 Python 3.8 以上，无第三方依赖。

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus && python3 install.py      # 装到本机找得到的 Claude Code / Codex / Hermes
```

然后跟 agent 说「**帮我建个知识库**」。它会先问你几个问题：要统一记录哪几类东西（比如「VPS、邮箱、手机号」）、哪些信息敏感、要不要多台机器同步。问完就生成本库规则、字段样板和使用说明，再用你给的一个真实例子建出第一页。

其它装法：`python3 install.py --help` 可以挑工具、加示例包、改名；也可以用 `npx skills add xtianowner/llm-wiki-ytplus -g -a claude-code -a codex`（会装整个仓库，约 260KB）。

## 用起来是什么样

| 你说 / 你做 | 记到哪 |
|---|---|
| 「hk01 换 IP 了」 | 档案 › VPS › hk01 的 IP 字段，页底留一行旧值和来源 |
| 「记一下这个坑怎么解决的」 | 知识 › 新建或并入已有的一页 |
| 丢一封续费邮件、一份合同 | 原件 + 资料摘要 + 受影响的档案 |
| 「哪些下个月到期？」 | 直接回答，说明依据哪几页 |

整个库就是一个 markdown 文件夹，用 Obsidian 或任何编辑器都能打开。完整示例见 [`examples/personal-it`](examples/personal-it)（假数据），里面还有一个扩展脚本：机器清单、到期提醒、生成 SSH 配置。

## 进阶

- **敏感信息**：`wiki-tool.py hook install` 装一个 git 钩子，也就是每次提交前自动跑的一小段检查脚本，发现明文密钥就拒绝提交。只有你能看的私有库，可以设 `secrets_policy: warn` 允许直接存密钥。详见 [sensitive-data](references/sensitive-data.md)
- **多台机器**：库放进一个中心 git 仓库，每台机器只和它同步，机器之间不直接推。详见 [git-and-remote](references/git-and-remote.md)
- **改成适合你的样子**：安装名、各种上限、敏感规则都能改，skill 本身也欢迎改。更新时 `install.py` 会先备份你改过的文件

## 出处与许可

代码与文档按 [MIT](LICENSE) 许可。思路来自 Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)；部分内容源自 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 的 `llm-wiki` skill（MIT）。作者形象按 CC BY 4.0 授权，保留「by XTian」署名即可使用，详见 [第三方声明](THIRD_PARTY_NOTICES.md)。本项目由作者与 AI agent（Claude Code）协作完成。

<div align="center">

by [XTian](https://blog.xtianowner.com/)

</div>
