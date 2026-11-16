# Weather 详情导航集成边界

06的开发领取 `claim-850d3da08cf24164b6f21465eba46435` 以已接受小时预报 `a4c5bce46cc82efa4ac7f67fded5782d824e4daa` 为基线，仅允许Weather目录。开发者在Weather内接入真实PageNavigator和release-only翻页；不能修改System。

实际System安装路径已返回 `weather_result->navigator`，与Hello既有注入方式相同。Weather固定交付并释放领取后，协调者安排独立集成写入，将 `weather->set_navigator(weather_result->navigator);` 放入安装成功分支；以实际最终代码为准，重新独立复验完整组合与城市选择器Back优先链。该行尚未写入，不能报告System导航闭环通过。

这是06既有共同App导航契约的必要接线，不新增导航模型、持续动画、离屏缓冲或无限Back栈。04／09审阅增量不等待06，也不混入小时预报或此项接线。完整构建、设备迁移与性能仍分别按原票执行。
