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

> **姊妹仓：[YXTian-shared](https://github.com/xtianowner/YXTian-shared)**——这边是方法，那边是这套方法长期每天用下来的样子和能直接拿走的内容（做法、读书、经验、试过的 skill、采集脚本）。这边每次发版先用新版体检那边，那边每次改动都用这边的最新版体检。

服务器、账号、手机号、案件、客户……交给 agent 记、交给 agent 管。基于 Andrej Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)，适用于 Claude Code、Codex、Hermes Agent 等支持 Agent Skills 的工具。

## 为什么做这个

我有很多台 VPS、域名、API 令牌和账号，想全部交给 agent 打理。Karpathy 的 LLM Wiki 编知识很好用，但管不了这些东西：实体页没有「IP、到期日、密钥在哪」这样的固定字段；机器换了 IP，它追加新说法，而我要的是直接改成新值；密钥写进去就散落到每一份克隆里；几个 agent 同时改，后写的会悄悄覆盖先写的。

结果每开一个新任务，都要重新跟 agent 交代一遍。于是在 Karpathy 的思路和 Hermes Agent 官方 skill 的基础上，补了一层「档案」和几条维护规矩。用下来发现这跟 VPS 无关：律所记案件、装修公司记工人，都是同一个问题，所以抽成通用的 skill 开源出来。

## 从这里学起

1. 先读 Karpathy 的原文 [LLM Wiki](references/karpathy-llm-wiki.md)（原文副本；[中文翻译](references/karpathy-llm-wiki.zh.md)）。十分钟，下面的一切都建立在它上面。
2. 再看这个版本补了什么、为什么：下一节，然后是[逐条对照](references/karpathy-pattern.md)。
3. 安装（见「快速开始」），对 AI 说「帮我建一个知识库」。它给你的库写的《使用说明》就是你的手册。

## 为什么公开，和别的有什么不一样

**为什么公开。** 我每天都在用它管自己的知识库：人、项目、机器、聊天记录、一整天的录音。里面每条规矩都是用的时候出过问题才加的，更新记录里写了是什么问题。公开出来，你可以直接从这里起步，不用从一张白纸开始。我自己的知识库是私有的；这个仓库只放方法，每次发版都从工作副本导出并扫描，确保不带我的任何数据。

**和 Karpathy 的原文比。** 原文是一份思路，里面说「具体细节由你的 agent 来补」。这是补完的一个版本，并且[逐条对照过原文](references/karpathy-pattern.md)：原文已有答案的，照用，不另做一套；原文留白的，补上：

| 原文留白的 | 这里怎么做 |
|---|---|
| 你手里会变的东西（IP、到期日、手机号） | 档案带固定字段；变了就直接改成新值 |
| 密码和个人信息 | 三档处理，带扫描和提交前检查 |
| 新开的对话不知道有知识库 | 在每个 AI 工具的说明文件里写几行指路，连同你的做事习惯 |
| 说明文件把每次对话的上下文吃掉 | 每个工具只写一份；指路、做事习惯、工具自动读的总量都有上限，重复读会报出来 |
| 页面上的旧值把 AI 带偏 | 页面只放现值，旧值在 git 里 |
| 好的回答留在聊天记录里就没了 | 费了功夫的回答存回成页面；长期一页没存，体检会提醒 |
| 库大到目录不够用 | 体检会说什么时候（500 页，或搜漏了），照原文的办法加搜索 |
| 原始材料越攒越多，把 AI 的上下文塞满 | 原始材料只在页面引用到的地方才打开 |
| 几个 AI、几台电脑同时写 | 一份私有的云端副本，写之前先同步 |
| 用的人不是开发者 | 建库时问几个问题，每个库带一份使用说明，每次回复说清记在了哪 |

**和别的知识库 skill 比。** 大多数只做「把读过的东西编成知识」。这个还管你手里这些东西的现状，并且是写给不会打开终端的人用的。

## 特性

- **原版思路全部保留**：资料只读、wiki 由 agent 维护；导入、查询、体检；目录和日志；好的回答存回 wiki。[逐条对照](references/karpathy-pattern.md)
- **档案**：按你说出的类别分组，每类一份字段样板；事实变了直接替换，旧值留在 git 里，不留在页面上
- **敏感信息三档**：明文、打码（`138****1234`）、只写存放位置；体检扫描，git 钩子拦截
- **多机多 agent**：一个中心仓库，写前先拉；日志自动合并不冲突
- **开工成本低**：查询先读目录，每页一行；超过 200 条才按节分目录
- **你看得懂**：每个库自带一份《使用说明》，每次写入都告诉你记在哪
- **每个会话都知道有这个库**：登记知识库时，工具会在 Claude Code、Codex、Gemini CLI 每次都加载的说明文件里写一小段话：库在哪、提到你的人和事先去库里搜，连同你的做事习惯；每个工具只写一份，有长度上限。之后装的新工具，下次对话开头自动补上

## 快速开始

**不想敲命令？**把这句话发给你的 AI（Claude Code、Codex 等），它会自己装好并帮你建库：

> 请按 https://raw.githubusercontent.com/xtianowner/llm-wiki-ytplus/main/INSTALL.md 的步骤，帮我安装这个 skill，然后帮我建一个知识库。

自己装的话，需要 Python 3.8 以上，无第三方依赖：

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus && python3 install.py      # 装到本机找得到的 Claude Code / Codex / Hermes
```

然后跟 agent 说「**帮我建个知识库**」。它会先问你几个问题：要统一记录哪几类东西（比如「VPS、邮箱、手机号」）、哪些信息敏感、要不要多台机器同步。问完就生成本库规则、字段样板和使用说明，再用你给的一个真实例子建出第一页。

建好的库放在你用户目录下的 `wiki-<名字>` 文件夹，并登记为这台电脑的默认知识库，以后开任何新对话都找得到。建库时会让你选择自动同步或手动同步。自动同步是推荐模式，AI 每次写入都会提交并同步到你确认过的私有仓库和分支；手动同步仍会本地提交，但推送前会问你。知识库永远不公开。换一台电脑时，跟那台电脑上的 AI 说一句：「把我 GitHub 上的 wiki-<名字> 知识库下载到这台电脑，设成默认知识库。」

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
| 「hk01 换 IP 了」 | 档案 › VPS › hk01 的 IP 字段；旧值和来源写进提交说明 |
| 「我哪台机器一年最贵？」 | 直接回答；因为读了三页才算出来，顺手存成一页对比 |
| 「记一下这个坑怎么解决的」 | 知识 › 新建或并入已有的一页 |
| 丢一封续费邮件、一份合同 | 原件 + 资料摘要 + 受影响的档案 |
| 「哪些下个月到期？」 | 直接回答，说明依据哪几页 |

整个库就是一个 markdown 文件夹，用 Obsidian 或任何编辑器都能打开。完整示例见 [`examples/personal-it`](examples/personal-it)（假数据），里面还有一个扩展脚本：机器清单、到期提醒、生成 SSH 配置。

## 进阶

- **搜索**：`wiki-tool.py search "一种说法" "另一种说法"` 按关键词找页，最像的排前面；加 `--raw` 搜原件。不用另装东西，中文能直接搜。命令由 AI 去跑，你照常提问就行
- **敏感信息**：`wiki-tool.py hook install` 装一个 git 钩子，也就是每次提交前自动跑的一小段检查脚本，发现明文密钥、断链、没登记进索引的页就拒绝提交，并说怎么改。只有你能看的私有库，可以设 `secrets_policy: warn` 允许直接存密钥。详见 [sensitive-data](references/sensitive-data.md)
- **多台机器**：库放进一个中心 git 仓库，每台机器只和它同步，机器之间不直接推。详见 [git-and-remote](references/git-and-remote.md)
- **我们在它上面分享的东西**：[YXTian-shared](https://github.com/xtianowner/YXTian-shared) 是这套方法长期每天用下来的样子：做法、读书笔记、经验、我们试过值得和知识库一起装的 skill，以及把录音、飞书、对 AI 说过的话收进库的采集脚本。合用的直接拿走
- **任何原始材料**：录音、聊天导出、你对 AI 说过的话、任何软件导出的文件，由你自己电脑上的 AI 取出来，用同一套办法存进库；一天的材料还可以整理成一页确认过的回顾：[workflows](references/workflows.md)
- **改成适合你的样子**：安装名、各种上限、敏感规则都能改，skill 本身也欢迎改。更新时 `install.py` 会先备份你改过的文件

## 出处与许可

代码与文档按 [MIT](LICENSE) 许可。思路来自 Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)；部分内容源自 [Hermes Agent](https://github.com/NousResearch/hermes-agent) 的 `llm-wiki` skill（MIT）。作者形象按 CC BY 4.0 授权，保留「by XTian」署名即可使用，详见 [第三方声明](THIRD_PARTY_NOTICES.md)。本项目由作者与 AI agent（Claude Code）协作完成。

<div align="center">

by [XTian](https://blog.xtianowner.com/)

</div>
