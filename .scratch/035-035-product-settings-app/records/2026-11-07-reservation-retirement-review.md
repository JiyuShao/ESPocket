# 一次性预约退役的独立复验

沿[用户C授权](2026-11-07-reservation-retirement-approved.md)推进。初版固定包 `/private/tmp/gen11-approved-user-retirement-1107/frozen-manifest.json` SHA256 `07653cfa117279d8aed56718a42dae182f8c310dd60900d3a7d13a5be6a4a10d` 经不同作者复验FAIL：`budget.py:14` 未将gen11的9个attempt ID传入既有AllocatedGuard，漏计9份primary不可变设备回执，共49,152分配字节。原29项Host controls仍raw0／0skip，默认入口raw2拒绝；这些不替代漏项的失败结论。

固定独立报告 `/private/tmp/gen11-approved-user-retirement-independent-review-1107/review.md` SHA256 `543fc6a5e7bee3dbb8d01933edb0848c9d0a860495a32f0b2baf86372303fbda`，manifest SHA256 `0a08350498237989e22d27253c0a53e3af69a421bddd17707738b70655dfccca`。审查进程已停止，资源operation-e089已安全释放；原包和失败证据保留。

原作者仅在新v2目录修正实际预算输入，增加针对缺失／错配／真实计入／近限拒绝的Host负控。补计后仍在现有预算内，无需扩容、删除旧证据或放宽退出围栏；固定后继须再次由不同作者复验，之后取得新鲜真实原生／OS／端口证据与精确执行回合GO，才能执行一次性退役。不重复询问已给出的用户C决定。

当前尚未退役；设备gen11／operation-5de789占用继续保留，最终设置UNKNOWN、restore_ok=false。没有串口打开、设备命令、刷写或真实恢复；未来刷写仍需原可信完整32MiB双读备份和数据／预检门槛。
