---
title: ""
type: entity
subtype: vps
hostname: ""
ip: ""                # @required
provider: ""
region: ""
os: ""
spec: ""
ssh_port: 22
ssh_user: root
key_ref: ""           # @ref  ssh-key:~/.ssh/id_ed25519_<name>
secret_ref: ""        # @ref  1password:... / env:... / none
jump: ""              # unique name of the jump host, if any
panel_url: ""
renew_at: ""
cost: ""              # e.g. 49.99 USD/年, 30 CNY/月
status: active        # @required  active | suspended | expired | retired
last_verified: ""     # @verified  only the date of a real login
services: []
---
# {title}

## 概况

- 用途：
- 配置：

## 访问

- 登录：`ssh {title}`（SSH 配置由 `it-tool.py ssh-config` 生成）
- 密码：见 `secret_ref`；私钥：见 `key_ref`。**不要在此粘贴密码或私钥。**

## 服务

| 服务 | 端口 | 配置路径 | 备注 |
|---|---|---|---|

## 变更记录

- {date} 登记

## 相关
