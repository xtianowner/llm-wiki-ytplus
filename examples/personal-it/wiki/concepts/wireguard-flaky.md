---
title: WireGuard 时通时断怎么排查
type: concept
created: 2026-11-30
updated: 2026-11-30
tags: [network]
sources: []
---
# WireGuard 时通时断怎么排查

## 当前结论

按顺序排除，前一步没排除就不往下走：

1. 本机代理的 TUN 模式是否截走了 WireGuard 出口的 UDP：把对端 IP 加进排除路由再试。
2. 两端是否用了同一对密钥（撞钥匙）：换一端重新生成。
3. 线路本身丢包：同一时段从另一条线路对照测试；确认是线路问题且只需要 SSH 时，改用反向 SSH。

适用机器：[[hk01]]、[[jp02]]。

## 变更记录

- 2026-11-30 登记
