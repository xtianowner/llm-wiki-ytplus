# llm-wiki-ytplus

<img src="assets/xtian.jpg" alt="XTian" width="160" align="right">

**让 AI agent 替你维护一个 markdown 知识库：既攒知识，也管你要长期跟踪的东西——服务器、账号、手机号、案件、客户……**

基于 Andrej Karpathy 的 [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) 思路，在 Hermes Agent 官方 `llm-wiki` skill 的基础上补了一层「档案」。适用于 Claude Code、Codex、Hermes Agent 以及其它支持 [Agent Skills](https://agentskills.io) 的工具。

[English](./README.md) · by [XTian](https://blog.xtianowner.com/)

<br clear="right">

## 为什么做这个

我手上有很多台 VPS、一批域名、各家平台的 API 令牌和账号，想全部交给 agent 打理。

先试了 Karpathy 提出的 LLM Wiki，以及社区里几个按这个思路做的 skill。读文章、编知识很好用，但管不了这些东西：

- 实体页只是一段文字，没有「这台机器的 IP、端口、到期日、密钥在哪」这种固定字段；
- 机器换了 IP，它们的做法是追加新说法、标记矛盾，而我要的是直接改成新值；
- 密钥、密码、客户手机号写进去就散落到每一份克隆里，没有任何防护；
- 好几个 agent 会同时改同一份库，后写的会悄悄覆盖先写的。

结果每开一个新任务，我都要重新跟 agent 交代一遍：哪台机器怎么登、令牌放在哪、哪些事要先问我。

于是我在 Karpathy 的思路和 Hermes Agent 官方 skill 的基础上，给实体页加了字段，加了几条维护规矩，先在自己服务器上的 agent 里用起来。现在 agent 开工只读一份 3KB 的目录，就知道去哪找、改完该做什么，不用我再讲。

用下来发现，这些规矩跟「VPS」没关系：律所要记案件和当事人，装修公司要记项目和工人，做运营的要记账号和手机号，都是同一个问题。所以把它抽成通用的 skill 开源出来。

## 和 Karpathy LLM Wiki 的关系

原文的核心全部保留：资料只读、wiki 由 LLM 维护、规则文件和人一起演进；导入、查询、体检三个操作；`index.md` 目录、`log.md` 日志；好的回答存回 wiki。逐条对照见 [`references/karpathy-pattern.md`](references/karpathy-pattern.md)。

在此之上补了这些：

| | 原版 | llm-wiki-ytplus |
|---|---|---|
| 管什么 | 知识 | 知识 + 你要长期跟踪的东西 |
| 实体页 | 一段文字 | 可以按你说出的类别分组，每类带一份字段样板 |
| 事实变了 | 追加新说法、标记矛盾 | 档案字段直接替换，旧值留一行变更记录；知识页分补充、取代、争议三种处理 |
| 敏感信息 | 没有处理 | 明文、打码、只写存放位置三档；体检扫描；git 钩子拦截 |
| 多个 agent 同时改 | 没有考虑 | 改前先拉、重读；日志自动合并 |
| 新任务开工 | 读大量页面 | 查询只读目录（≤3KB），修改再读规则（合计 ≤6KB） |
| 用户看得懂吗 | — | 每个库自带一份《使用说明》；每次写入都告诉你记在哪 |

## 安装

需要 Python 3.8 以上，不依赖任何第三方库。

```bash
git clone https://github.com/xtianowner/llm-wiki-ytplus.git
cd llm-wiki-ytplus
python3 install.py                        # 装到本机找得到的 Claude Code / Codex / Hermes
```

按需挑着装：

```bash
python3 install.py --target claude        # 只装到 Claude Code（可重复：--target codex …）
python3 install.py --target ~/my/skills   # 装到任意 skills 目录
python3 install.py --with personal-it     # 加装「个人 IT」示例包（机器清单、到期提醒、生成 SSH 配置）
python3 install.py --name my-wiki         # 换个安装名
python3 install.py --dry-run              # 只看会做什么
```

更新就是重新跑一遍同样的命令。你改过的文件会先备份到 `~/.llm-wiki-ytplus/backups/` 再更新；你自己加的文件不动。卸载：`python3 install.py --uninstall`。

不想跑脚本的话，`npx skills add xtianowner/llm-wiki-ytplus`，或者把 `SKILL.md`、`references/`、`scripts/` 拷进工具的 skills 目录也行。

## 第一次用：一次简短的访谈

跟 agent 说「帮我建个知识库」。它会问你最多 10 个问题：这个库给谁用、**你要统一记录哪几类东西**（比如「VPS、邮箱、手机号」，或者「案件和当事人」）、每类最常查什么、哪些信息敏感、真值存在哪、要不要多台机器同步……

问完它会生成本库规则、每类的字段样板、一份给你看的《使用说明》，并用你给的一个真实例子建出第一页给你确认。只做一次；以后想加新类别，说一句「以后 xxx 也要统一记」就行。

**类别只来自你说出的话**，agent 不会自己发明类别，也不会把你举的例子当成类别。

## 库里有什么

整个库就是一个 markdown 文件夹，用任何编辑器或 Obsidian 都能打开。

| 中文名 | 位置 | 是什么 |
|---|---|---|
| 本库规则 | `SCHEMA.md` | 这个库记哪几类、每类什么字段、哪些要打码、哪些改动先问你 |
| 目录 | `index.md` | 每页一行；agent 每次先读它 |
| 日志 | `log.md` | 什么时候改了什么 |
| 档案 | `entities/<类别>/` | **一个具体的东西一页**（一台服务器、一个客户），顶部是固定字段 |
| 知识 | `concepts/` | **怎么回事、怎么做**：方法、流程、经验 |
| 对比、问答 | `comparisons/`、`queries/` | 值得留下的分析和回答 |
| 资料摘要、原件 | `sources/`、`raw/` | 你交的资料：原件不改，另写一页摘要 |
| 使用说明 | `使用说明.md` / `GUIDE.md` | 写给你看的：你说什么会记到哪 |

## 日常怎么用

你只管说话、交资料、提问，记录和整理由 agent 做：

| 你说 / 你做 | 记到哪 |
|---|---|
| 「hk01 换 IP 了」 | 档案 › VPS › hk01 的 IP 字段，页底留一行旧值和来源 |
| 「新买了一台 VPS」 | 档案 › VPS › 新建一页，目录加一行 |
| 「记一下这个坑怎么解决的」 | 知识 › 新建或并入已有的一页 |
| 丢一封续费邮件、一份合同 | 原件 + 资料摘要 + 受影响的档案 |
| 「哪些下个月到期？」 | 直接回答，说明依据哪几页；值得留的分析存起来 |
| 「体检一下」 | 明文密钥、断链、漏登记、太久没核实、挂太久的争议 |

每次写完，agent 都会告诉你记在哪：「已记到 档案 › VPS › hk01 的到期日（`entities/vps/hk01.md`）」。

## 敏感信息与 git 钩子

字段分三档：**明文**（IP、地址）、**打码**（`138****1234`）、**只写存放位置**（`env:VPS_HK01_PW`、`1password:infra/hk01`）。体检会扫描私钥、密码、常见 API 令牌，以及你自己加的格式（比如身份证号）。

库放进 git 后，可以装一个**钩子**：git 在每次提交之前自动跑的一小段检查脚本（不是 AI，不花 token）。发现明文密钥就拒绝这次提交。

```bash
python3 <skill>/scripts/wiki-tool.py --wiki <库> hook install
```

如果库是只有你能看的私有仓、你就想直接存密钥，在本库规则里设 `secrets_policy: warn`：体检照样列出，钩子不再拦。

## 多台机器、多个 agent

把库放进一个中心 git 仓库（Forgejo、GitLab、GitHub 私有仓都行），每台机器各自克隆，**只和中心仓库同步，机器之间不直接推**。agent 写之前先拉、写完马上推；`log.md` 用 git 的 union 合并，两边同时记日志也不冲突。细节见 [`references/git-and-remote.md`](references/git-and-remote.md)。

## 改成适合你的样子

这是一个起点，不是标准答案：

- **安装名**可以改（`--name`），只要 SKILL.md 的 `name` 和目录名一致；
- 手稿区、各种上限、敏感规则、哪些改动要先问，写进本库规则就能改；
- **skill 本身也可以改**：加你所在行业的扩展脚本（参考 `examples/personal-it/scripts/it-tool.py`）、换存值通道、改措辞。Hermes 这类会自我改进的 agent 在使用中改 skill 也是正常的；
- 升级时保住改动：安装脚本会把你改过的文件备份出来；更稳的做法是把你的版本放在 git 的一个分支上，新版发布后合并进来。

## 仓库里有什么

| 路径 | 是什么 |
|---|---|
| `SKILL.md` | agent 的入口（≤5KB） |
| `references/` | agent 按需读的细则：访谈、本库规则模板、导入/查询/体检、敏感信息、git、使用说明模板、手稿区、存储后端取舍、与 Karpathy 原文对照 |
| `scripts/wiki-tool.py` | 建库、建页、体检、手稿区、git 钩子 |
| `examples/personal-it/` | 示例：完整的个人 IT 样例库（假数据）+ 扩展脚本 |
| `install.py` | 安装 / 更新 / 卸载 |
| `tests/` | 端到端测试：`python3 -m unittest discover -s tests` |

## 出处与许可

- 思路：Andrej Karpathy, [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
- 部分内容源自 Hermes Agent 的 `llm-wiki` skill（MIT，© Nous Research），保留原许可声明，见 [`LICENSE`](LICENSE)
- 代码与文档：MIT
- 作者形象 `assets/xtian.jpg`：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.zh-hans)，使用时保留「by XTian」署名和指向 <https://blog.xtianowner.com/> 的链接，见 [`assets/LICENSE.md`](assets/LICENSE.md)
- 开发过程：作者与 AI agent（Claude Code）协作完成，并用全新的 agent 会话做过非 IT 行业（律所）的从零建库验收
