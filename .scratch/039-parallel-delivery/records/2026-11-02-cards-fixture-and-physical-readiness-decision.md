# Cards 夹具修复与用户物理验收准备

稳定决定：`cards-fixture-and-physical-readiness-20261102-01`。用户本轮明确决定：当前 Cards 失败属于过期测试配置，按配置修复，不改变产品契约；更新 fixture／映射并重跑自动测试，继续合并后正式构建、manifest、最终组合与真机自动测试。用户现在可进行人工验收；须在新产品候选和自动测试达到边界后准备屏幕、触摸、音频、蓝牙、250ms响应及实际 Cards 交互。保留历史 UNKNOWN，先不释放预约；收费云 CI 保持禁用。

既有离线诊断仍有效：旧普通候选的 `cards_v1` 左右序列为空，生产配置关闭 RAM Card 样例；真实 Owner 对空序列映射为 `shell.battery`／`shell.brightness`。旧自动测试直接要求 Native／Runtime 样例 Card，所以首步返回 Battery 时失败。现有代码与证据没有证明产品 Card 契约出错。固定诊断、33 输入与原失败轨迹位于 `/private/tmp/espocket-cards-frontier-offline-20261102/`，不把旧失败改记通过。

实施边界为原[039/05](../issues/05-unified-acceptance-pilot.md)的测试配置后继：核对实际产品配置与 Owner 映射，显式绑定夹具前置，避免把 Battery 当作样例 App Card。保留原 Native／Runtime 样例的完整打开、Root／Detail、Back、边界、息屏和唤醒覆盖，区分当前普通候选与配置了样例序列的场景，不用删除断言或自动忽略失败宣布 App Card 已验。不得通过原始 NVS／Flash 写入或改产品行为制造测试前置。

新旧源码和测试输入、配置、实际持久化数据、候选 manifest／hash、端口／USB身份、hello、自动结果、物理待办和恢复状态分别绑定。仍未生成覆盖全部待发布增量的新产品候选，不能把 dfe600f18 的旧自动结果当作新候选通过。物理验收入口须等准备完成再交付用户，不能以人工现在可用替代生产与自动门槛。

实际设备释放继续暂停；受限释放入口的实现与离线复验继续，但不在本决定下执行释放。原预约及历史 UNKNOWN 原样保留。
