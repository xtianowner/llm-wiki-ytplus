---
managed_by: llm-wiki-ytplus
requires_skill: 0.1.0
language: zh
inbox_dir:
created: 2026-11-30
updated: 2026-11-30
leak_patterns:
  - (?<!\d)1[3-9]\d{9}(?!\d)
---

# 本库规则

## 用途

个人 IT 资产登记：VPS、邮箱、手机号统一记录，交给 agent 长期维护；顺带积累运维经验。

## 档案类别

用户 2026-11-30 明确说的：「VPS 要统一记录，后续还有邮箱、手机号」。新增、改名、合并类别先问。

| 类别 | 文件夹 | 一页是什么 | 唯一名 | 样板 |
|---|---|---|---|---|
| VPS | `entities/vps/` | 一台服务器 | ssh 别名，如 `hk01` | `entities/vps/_template.md` |
| 邮箱 | `entities/email/` | 一个邮箱账号 | 服务商-用途，如 `gmail-main` | `entities/email/_template.md` |
| 手机号 | `entities/phone/` | 一个号码 | 运营商-后四位，如 `cm-0000` | `entities/phone/_template.md` |

## 字段约定

- `status`：active | suspended | expired | retired。
- `renew_at` 写到期日；`cost` 写「金额 币种/年」或「/月」，扩展脚本 `it-tool.py` 会汇总。
- `jump` 写跳板机的唯一名；`key_ref` 写 `ssh-key:<私钥路径>`。

## 敏感信息

- 打码：手机号、邮箱地址。
- 只写指针：服务器密码、面板密码、邮箱密码，真值在 1Password（`1password:`）或本机 `.env`（`env:`）。
- 用户明确允许的明文：无。

## 先问

默认规则，无增减。

## 导入方式

一份一份导入，每份先讨论要点。

## 标签表 <!-- tag-taxonomy -->

标签只标跨类别的主题，不重复档案类别（不打 vps、email 这类）。页面上用的标签必须先列在这里。

- `proxy` — 跑代理、翻墙线路的机器或服务
- `dev` — 开发、测试用途
- `network` — 组网、隧道、连通性问题
- `billing` — 涉及续费、扣费、套餐

## 本地备注

- 扩展脚本：`examples/personal-it/scripts/it-tool.py`（机器清单 / 到期提醒 / 生成 SSH 配置）。
