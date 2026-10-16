# 2026-10-17 — 设备导航点击链路探测

## 范围

设备 `c60a29d3b`（MAC `a0:f2:62:e3:0b:68`，串口 `/dev/cu.usbmodem2101`）部署当前普通候选 `e05d59c08` 后，重跑导航套件并对 Launcher 固定入口做受控合成点击探测。该证据类型为 `synthetic-input`，不代表实体触摸或视觉验收。

## 结果

- 候选 `e05d59c08` 的启动、开发者模式、快照和资源身份校验通过。
- Watch Face、Launcher、Brightness Card、Quick Settings 之间的合成滑动全部通过。
- 在 Launcher 上点击 Native 固定入口（截图确认按钮中心为 `(233,126)`）未产生 App 启动；快照持续为 Launcher，串口没有 `Opened Hello Native`、`Launch rejected` 或 `App started`。
- 以不同纵坐标、转置坐标和 500ms 长按重复探测，所有固定按钮均无 action。
- 为区分候选回归，临时刷入既有候选 `923b02801` 做同一路径对照；旧候选同样无法通过合成点击启动 Native。对照完成后已恢复并确认当前候选 `e05d59c08`。

原始报告与日志保存在：

- `/private/tmp/espocket-29fca1b-physical/navigation-rerun-4/`
- `/private/tmp/espocket-29fca1b-physical/navigation-rerun-3/`（首次串口权限失败，不作设备结果）
- `/private/tmp/espocket-29fca1b-launcher-probe.log`
- `/private/tmp/old-tap.log`
- `/private/tmp/espocket-current-identity.log`

## 判定

这次失败不能归因于 `29fca1b` 或当前 Launcher 源码：旧候选也复现同样现象，且滑动 Owner 路径正常。当前更像设备触摸输入／LVGL 指针事件链路或当前设备状态问题；没有足够证据修改生产代码。实体触摸、声学、打断和视觉条件仍按原票保留。

## 其他验证

`python3 scripts/check.py` 通过：188 项 host tests，2 项既有条件跳过；Markdown 检查通过 379 个文件。工作树没有源码变更。
