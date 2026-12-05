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
- **开工成本低**：查询先读目录，每页一行；超过 200 条才按节分目录
- **你看得懂**：每个库自带一份《使用说明》，每次写入都告诉你记在哪
- **每个会话都知道有这个库**：登记知识库时，工具会在 Claude Code、Codex、Gemini CLI 每次都加载的说明文件里写一小段话：库在哪、提到你的人和事先去库里搜。之后装了新工具，重跑一次 `register`

## 快速开始

**不想敲命令？**把这句话发给你的 AI（Claude Code、Codex 等），它会自己装好并帮你建库：

> 请按 https://raw.githubusercontent.com/xtianowner/llm-wiki-ytplus/main/INSTALL.md 的步骤，帮我安装这个 skill，然后帮我建一个知识库。

自己装的话，需要 Python 3.8 以上，无第三方依赖：

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus && python3 install.py      # 装到本机找得到的 Claude Code / Codex / Hermes
```

然后跟 agent 说「**帮我建个知识库**」。它会先问你几个问题：要统一记录哪几类东西（比如「VPS、邮箱、手机号」）、哪些信息敏感、要不要多台机器同步。问完就生成本库规则、字段样板和使用说明，再用你给的一个真实例子建出第一页。

建好的库放在你用户目录下的 `wiki-<名字>` 文件夹，并登记为这台电脑的默认知识库，以后开任何新对话都找得到。换一台电脑时，跟那台电脑上的 AI 说一句：「把我 GitHub 上的 wiki-<名字> 知识库下载到这台电脑，设成默认知识库。」

以后出了新版本，AI 会在用到知识库的对话开头告诉你新版有什么变化，问你要不要更新：说「更新」就装好，说「先不」当天就不再问。

其它装法：`python3 install.py --help` 可以挑工具、加示例包、改名；也可以用 `npx skills add xtianowner/llm-wiki-ytplus -g -a claude-code -a codex`（会装整个仓库，约 260KB）。

## 库里只有两个板块：档案和知识

| 板块 | 放什么 | 怎么判断 |
|---|---|---|
| **档案** | 一个个具体的「东西」：项目、服务器、域名、账号、手机号、客户…… | 能说出「这一个」的，就是档案 |
| **知识** | 怎么做、经验、流程、规定 | 讲「怎么回事、怎么办」的，就是知识 |

档案按你说的类别分组（比如「项目」「服务器」）；「这个项目用了哪台服务器」靠两张档案之间的链接连起来。目录、日志、原件这些配套由 AI 自己维护，你不用管。

**知识和 skill 有什么区别？**知识记在**你的库**里，是你的事实和经验（「劳动仲裁时效一年」），AI 需要时去查；skill 装在 **AI 工具**里，是教 AI 怎么做一类事的方法（这个 llm-wiki-ytplus 本身就是一个 skill）。一句话分法：要 AI **记住**的，进知识；要 AI **学会照着做**的，做成 skill。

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
- **精选 skill**：我们在实际使用里试过、觉得值得和知识库一起装的别家 skill，比如抖音官方命令行（把你自己视频的文字稿收进库里）。都用发布方自己的官方安装程序安装，`python3 install.py --with douyin-open-cli`。清单、入选标准、每个能做什么和会动到什么，见 [recommended-skills](references/recommended-skills.md)
- **改成适合你的样子**：安装名、各种上限、敏感规则都能改，skill 本身也欢迎改。更新时 `install.py` 会先备份你改过的文件

## 出处与许可

代码与文档按 [MIT](LICENSE) 许可。思路来自 Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)；部分内容源自 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 的 `llm-wiki` skill（MIT）。作者形象按 CC BY 4.0 授权，保留「by XTian」署名即可使用，详见 [第三方声明](THIRD_PARTY_NOTICES.md)。本项目由作者与 AI agent（Claude Code）协作完成。

<div align="center">

by [XTian](https://blog.xtianowner.com/)

</div>
