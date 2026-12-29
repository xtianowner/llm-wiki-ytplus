<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/xtian-wiki-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/xtian-wiki-light.png">
  <img src="assets/xtian-wiki-light.png" alt="XTian" width="112">
</picture>

# llm-wiki-ytplus

**AI 把最新情况写进 Markdown 知识库，Git 保留每次修改。**

[![License: MIT](https://img.shields.io/github/license/xtianowner/llm-wiki-ytplus)](LICENSE)
[![Release](https://img.shields.io/github/v/release/xtianowner/llm-wiki-ytplus)](https://github.com/xtianowner/llm-wiki-ytplus/releases)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-compatible-6f42c1)](https://agentskills.io)

[English](README.md) | **简体中文**

</div>

让 Claude Code 记下 `hk01` 的新 IP。下次在 Codex 或 Hermes Agent 里新开对话，问「hk01 现在的 IP 是多少？」只要共用同一个知识库，AI 就能给出新地址和档案链接。

<p align="center"><img src="assets/demo-workflow.gif" alt="llm-wiki-ytplus workflow: update record in place, pre-commit guard, instant recall across sessions" width="840"></p>

*动图简化了提交前检查和自动同步的过程。仓库里另附的[示例档案](examples/personal-it/wiki/entities/vps/hk01.md)放在 `entities/vps/hk01.md`，内容是 `ip: 203.0.113.10` 和 `renew_at: 2027-03-14`。*

> **姊妹仓库 [YXTian-shared](https://github.com/xtianowner/YXTian-shared)** 展示这套方法每天用起来是什么样。这边每次发版前都拿那边的知识库做检查，那边每次改动也会用这边的最新版检查。

## 3 分钟体验（无需配置）

准备好 Git 和支持 SQLite FTS5 的 Python 3.8 或更高版本就能试。示例全是假数据，无需安装 skill、AI 工具或第三方 Python 包。

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus
python3 scripts/wiki-tool.py --wiki examples/personal-it/wiki check
python3 scripts/wiki-tool.py --wiki examples/personal-it/wiki search "vps" "renewal"
```

`check` 应显示 `7 page(s)` 和 `0 error(s)`。关键词 `vps` 能找到 3 台服务器的档案和[年度费用对比](examples/personal-it/wiki/comparisons/vps-yearly-cost.md)，结果带文件路径和行号。<br>
搜索支持中、英、日、韩文。把搜索词换成 `"hk01" "到期"` 就能看到到期日，也可以直接用 Obsidian 打开 [`examples/personal-it/wiki`](examples/personal-it/wiki)。

## 纯 Markdown + Git 对比数据库记忆方案

如果你在考虑 GBrain、Mem0 或向量数据库，先看平时改的是哪份数据，备份时要带走什么。即使用 MCP 连接 AI，这两件事也取决于数据存在哪里。

| 用途 | llm-wiki-ytplus | 以数据库为准的记忆方案 |
|---|---|---|
| 安装与运行 | Git 加 Python 脚本。无需常驻进程或数据库服务，搜页面时用 SQLite 在内存里建索引。 | 可以用嵌入式数据库、自建服务，或接入托管 API。 |
| IP、到期日变了 | 直接替换原字段，用 `git log -p` 查旧值。 | 更新记录或写入新版本。能追溯哪些历史取决于表结构和服务。 |
| 阅读与编辑 | 用 Obsidian 或任意编辑器直接打开 Markdown 文件。 | 通过客户端、API 或与数据库同步的文件读写。 |
| 敏感信息 | `check` 按明文、打码、只记存放位置三档检查字段。Git 钩子在提交前按已知密钥格式扫描暂存文件。 | 数据库权限控制谁能访问，写入前如何过滤由应用决定。 |
| 多机同步与迁移 | 每台机器从同一个私有 Git 仓库克隆，页面和历史一起带走。 | 多端连接同一个服务，或在数据库之间复制。迁移时用备份或导出文件。 |

向量索引能找意思相近的说法。这个 skill 按关键词和别名搜索，带上主机名或页面里的原词更容易找到。

## 快速开始

**让 AI 帮你装。** 把下面这句话发给 Claude Code、Codex 或其他支持 Agent Skills 的工具。

> 请按 https://raw.githubusercontent.com/xtianowner/llm-wiki-ytplus/main/INSTALL.md 的步骤，帮我安装这个 skill，然后帮我建一个知识库。

**自己装。** 刚跑过上面的示例，直接执行最后一行即可。安装脚本只用 Python 标准库，会把 skill 装到本机找到的 Claude Code、Codex 和 Hermes 里。

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus
python3 install.py
```

然后跟 AI 说「**帮我建个知识库**」。它会问你要记哪几类东西、哪些字段敏感、几台电脑要不要同步。问完就写好本库规则、字段样板和使用说明，再和你一起建第一张真实档案。

知识库放在 `~/wiki-<名字>`，登记为这台电脑的默认库。建库时可以选同步方式。

- **自动同步（推荐）** 每次修改后，AI 提交改动并推送到你确认过的私有仓库和分支。
- **手动同步** AI 在本机提交，推送前会先问你。

换电脑时，跟那台电脑上的 AI 说「把我 GitHub 上的 `wiki-<名字>` 下载到这台电脑，设成默认知识库」。有新版本时，AI 会在对话开头告诉你改了什么，问你要不要更新。说「先不」，当天就不再问。

用 `python3 install.py --help` 可以挑工具、加示例包、改名。也可以用 `npx skills add xtianowner/llm-wiki-ytplus -g -a claude-code -a codex` 安装整个仓库。

## 为什么做这个

我以前每开一个新对话，都要重新交代说的是哪台服务器、什么时候到期、密钥放在哪。聊天记录里可能有同一台机器的三个 IP。我希望打开档案只看到现在用的那个，想查哪天换的，也有地方查。

我在 Andrej Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) 和 Hermes Agent 的知识库 skill 上加了档案，字段由你来定。我用它记服务器、域名和账号，律所也可以用它记案件和客户。

## 从这里学起

1. 读 Karpathy 的 [LLM Wiki 原文](references/karpathy-llm-wiki.md) 或[中文翻译](references/karpathy-llm-wiki.zh.md)。
2. 看下面这张表，或读[逐条对照](references/karpathy-pattern.md)。
3. 按[快速开始](#快速开始)建库。AI 会按你选的类别写一份《使用说明》。

## 为什么公开，和别的有什么不一样

我每天用它记人、项目、机器，整理聊天记录和录音。每条规矩解决过什么问题，都写在[更新记录](CHANGELOG.md)里。我的知识库保留在私有仓库，每次发版只导出公开文件，再做一次扫描。

**和 Karpathy 的原文比。** 原文给出了工作方法，把实现细节留给使用者和 AI。这个 skill 把其中一些细节定了下来。

| 原文留白的 | 这里怎么做 |
|---|---|
| IP、到期日、手机号这类会变的信息 | 每类档案有字段样板，变了就替换原值。 |
| 密码和个人信息 | 分三档处理，带扫描和提交前检查。 |
| 新对话不知道有知识库 | 在 AI 工具的说明文件里写上库的位置和你的做事习惯。 |
| 说明文件占掉太多上下文 | `check` 检查重复内容，分别统计指路说明、做事习惯和自动加载的总量。 |
| 旧值把 AI 带偏 | 页面只留现值，旧值进 Git 历史。 |
| 好的回答埋在聊天里 | 费了功夫的回答存回知识库。一直在用却很久没存过，体检会提醒。 |
| 目录不够用了 | 超过 500 页，或日志里记过漏查，体检就会建议用搜索。 |
| 原始材料太长 | AI 只打开页面引用的部分。 |
| 几个 AI、几台电脑同时写 | 写之前先从同一个私有仓库同步，只提交自己改的文件。 |
| 用的人不熟悉终端 | 建库时问几个问题，每个库有使用说明，每次改完说清记在了哪。 |

**和其他知识库 skill 比。** 除了整理读过的资料，你还能按字段查询手上这些东西的现状。[个人 IT 示例](examples/personal-it)就用档案里的字段算出了每台机器的年费。

## 特性

- **资料有出处。** 原件保持不变。AI 把资料摘要和档案连起来，维护目录和日志，把有用的回答存回库里。
- **档案有样板。** 每类一份。搜索能识别别名，`check` 会提醒重名档案，以及引用的原文变过、需要复核的回答。
- **敏感字段分三档。** 可以记明文、打码后的值（如 `138****1234`），或只记密钥存放位置。
- **多个会话同时改。** `wiki-tool.py commit` 只提交指定文件。两边都往 `log.md` 追加内容时，Git 会自动保留双方新增的行。
- **目录每页一行。** 单节超过 50 条或总目录超过 200 条时，可以拆出分目录。
- **新对话能找到库。** 登记时会把库的位置、查询要求和做事习惯写进 Claude Code、Codex、Gemini CLI 的说明文件。之后装的新工具，下次会话检查时会补上。
- **每个库都有说明。** 用平常话问就行，改完 AI 会告诉你写进了哪一页。

## 库里只有两个板块：档案和知识

| 板块 | 放什么 | 怎么判断 |
|---|---|---|
| **档案** | 项目、服务器、域名、账号、手机号、客户 | 能指出具体是哪一个吗？ |
| **知识** | 解释、做法、经验、规定 | 讲的是为什么、怎么办吗？ |

档案按你说的类别分组。要记一个项目用了哪台服务器，把两张档案连起来就行。目录、日志和原件都由 AI 管理。

**知识和 skill 有什么区别？** 这次怎么修好了网络，写进知识库。以后每次排查网络都要照着做的步骤，可以写成 skill，装到 AI 工具里。

## 用起来是什么样

| 你说或做的事 | AI 怎么处理 |
|---|---|
| 「hk01 换 IP 了」 | 改 VPS 档案里的 `ip` 字段，把旧值和来源写进提交说明。 |
| 「我哪台机器一年最贵？」 | 读三张档案，算完回答，再存成一页对比。 |
| 「记一下这个问题怎么解决的」 | 更新已有的知识页，或新建一页。 |
| 交给它一封续费邮件、一份合同 | 保留原件，写资料摘要，更新受影响的档案。 |
| 「哪些下个月到期？」 | 直接回答，附上依据的页面。 |

[完整示例](examples/personal-it)还带了一个扩展脚本，可以列机器清单、提醒续费、生成 SSH 配置。

## 进阶

- **搜索。** `wiki-tool.py search "一种说法" "另一种说法"` 按关键词给页面排序。加 `--raw` 搜原件，原件的搜索缓存放在库外。
- **敏感信息。** `wiki-tool.py hook install` 安装提交前检查。它扫描暂存文件里的已知密钥格式，也会拦住新引入的断链、缺失的必填字段和没进目录的页面。私有库可以用 `secrets_policy: warn` 让密钥匹配只报警、不拦截。详见[敏感信息处理](references/sensitive-data.md)。
- **多台机器。** 每台机器只和同一个中心仓库同步。详见 [Git 与远端仓库](references/git-and-remote.md)。
- **配套材料。** [YXTian-shared](https://github.com/xtianowner/YXTian-shared) 里有读书笔记、经验、试过的 skill，以及采集录音、飞书内容和 AI 对话的脚本。
- **其他来源。** 聊天导出、文件、一天的录音都能整理成相互关联的页面，也能汇成一页经过核对的回顾。详见[工作流程](references/workflows.md)。
- **按需修改。** 安装名、各项上限、处理规则和 skill 本身都能改。更新前 `install.py` 会先备份你改过的文件。

## 出处与许可

代码与文档按 [MIT](LICENSE) 许可。思路来自 Andrej Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)，部分内容源自 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 的 `llm-wiki` skill（MIT）。作者形象按 CC BY 4.0 授权，保留「by XTian」署名即可使用，详见[第三方声明](THIRD_PARTY_NOTICES.md)。本项目由作者与 AI agent（Claude Code）协作完成。

<div align="center">

by [XTian](https://blog.xtianowner.com/)

</div>
