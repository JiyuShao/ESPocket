# 03 — 系统交互模型

## 目的

本模型定义 Watch Face、Cards、Launcher、Quick Settings、App 与 Display State 之间的用户可见关系，确保触控、PWR 与 Assistant 不会产生互相矛盾的导航结果。

## 用户结果

- 用户总能用 PWR 回到 Watch Face，或在 Watch Face 上关闭屏幕。
- 用户能预测 App 内 Back 返回哪里，并区分 Home、Back 与 Screen Off。
- 完整 App 页面的普通滚动和横滑不会被 Home Space 导航占用。
- 息屏和唤醒不会改写仍然有效的页面状态。

## 产品要求

| ID | Requirement |
|---|---|
| INT-001 | Watch Face 必须是唯一 Home，也是 Home Space 的中心锚点。 |
| INT-002 | 从 Watch Face 上滑必须进入 Launcher，下滑必须打开 Quick Settings，左右滑必须在 Cards 间移动；Launcher 与 Cards 属于 Home Space，Quick Settings 为可从各页面打开的临时系统覆盖。 |
| INT-003 | 任一时刻必须只有一个顶层 Surface 可见；临时系统层不得进入普通 Back 历史。 |
| INT-004 | PWR 短按在亮屏非 Home 时必须返回 Watch Face，在亮屏 Watch Face 时必须息屏，在息屏时必须唤醒；Watch Face 选择模式中先确认并退出选择模式，再次短按才息屏。 |
| INT-006 | Home 与 Back 必须保持不同语义，不得互相替代。 |
| INT-007 | Screen Off 必须与导航状态正交；目标仍有效时唤醒恢复原页面，目标失效时返回 Watch Face。 |
| INT-008 | 息屏期间触摸不得触发页面动作；基础唤醒入口为 PWR。 |
| INT-010 | Card 是 Home Space 中的一级位置，可展示 Shell 内容或同一 App 的专门 App Card 形态；需要多级流程时进入完整 App 页面。 |
| INT-011 | Launcher 只负责发现和启动 App，不得成为 Home。 |
| INT-017 | 从 Launcher 内容区域向下、左右 Card 向表盘方向滑动时，必须能返回 Watch Face；Quick Settings 向上收起并恢复仍有效的原页面；周边页应有轻微的返回方向提示。 |
| INT-018 | Circular Shell 的 Launcher 使用每组最多六个入口的三列两行固定网格，底部显示组号；点底部分页按钮循环切组，左滑下一组、右滑上一组，手势越过阈值并松手后一次切换，不连续滚动或播放整屏翻页动画。任意组内容区下拉返回 Watch Face，顶部边缘仍优先打开 Quick Settings；拉动期间提供返回提示并取消本次触摸的 App 点击。滑动到首末边界保持当前组，末组不重排槽位；重新进入 Launcher 从第一组开始。 |
| INT-019 | 用户可增删和排序左右 Card；Quick Settings 与 Launcher 的位置固定。 |
| INT-020 | 所有页面不得显示 Shell 常驻顶部状态栏。App 自行呈现所需状态信息；临时系统告警可覆盖当前页面。 |
| INT-022 | Launcher 与 Cards 以反方向手势返回 Watch Face；Quick Settings 收起恢复原页面；App 的子页面 Back 返回 App 页面栈的上一项，App Root 没有 Back。 |
| INT-023 | App 子页面默认提供可见 Back 与 Edge Back；App 可以接管两种默认入口，自定义返回 UI 与手势，也可不显示可见 Back；自定义返回使用统一 Back 语义。普通滚动、横滑与 Long Press 归 App；顶部边缘下拉保留为全局 Quick Settings 入口；PWR Home 不可关闭。 |
| INT-024 | App Card 上的横滑由 Home Space 处理；Card 内纵向交互与轻量操作归 App。Card 打开完整 App 后，PWR Home 直接返回 Watch Face。 |
| INT-025 | 完整 App 页面的 Back 请求可由 App 暂缓确认；待决期间不得重复执行 Back，超时必须取消并报告错误。PWR Home、App 停止或崩溃使待决请求失效。 |
| INT-026 | Quick Settings 的直接切换必须立即生效并停留在原 Surface；进入完整 Settings App 后遵守 App Page 栈与 Root 无 Back 的规则。 |
| INT-028 | Quick Settings 打开时临时优先显示并保留底层请求身份；收起后只恢复仍有效的请求。其余情况下确认弹窗、键盘与 Loading 同时存在时，确认弹窗优先接收输入；键盘暂停输入并保留草稿，仅在弹窗结束且原请求仍有效时恢复；Loading 为最低优先级反馈。 |
| INT-029 | 键盘呈现期间的 Back 必须取消当前输入，不得导航底层 App 页面；这不产生 App Page 栈的 pop，App Root 无页面 Back 的规则保持有效。 |
| INT-030 | 同一处理周期内，PWR 必须先于尚未提交的确认或输入结果处理；已提交的操作继续按真实 Owner 结果核实，不得报告为已撤销。 |
| INT-031 | 系统拥有的提示可以在 Home 后继续呈现；Watch Face 上的 PWR 仍按 INT-004 息屏。息屏期间暂停提示的自动关闭呈现计时，唤醒后仅恢复仍有效的提示。 |
| INT-032 | 提示呈现计时暂停不得延长操作超时、授权期限或 Owner 生命周期；请求失效后不得因为唤醒而重新获得执行资格。 |
| INT-033 | 首版 Loading 必须覆盖 App 启动等待和 App 主动请求的等待反馈；具体操作的进度、超时、取消与结果继续由真实 Owner 定义。 |
| INT-035 | 任一正常运行的亮屏页面均支持顶部边缘下拉打开 Quick Settings；松手后呈现临时系统覆盖，不改变 App Page 栈或 Running Instance。收起恢复原页面，Home 清除临时覆盖；底层确认期限和操作超时不得延长。 |
| INT-034 | App 启动期间，有效 PWR 短按被识别后，返回 Watch Face 的目标上限为 250 ms；Loading 呈现不得替代该响应要求的验证。 |
| INT-036 | Watch Face 有可用表盘时支持长按进入选择模式，移动取消长按；左右滑动立即应用并持久化，点击表盘或 PWR 确认退出，不提供取消或 Edge Back。顶部边缘 Quick Settings 仍可打开并恢复选择模式。重启恢复最后 ID，失效 ID 回退首个可用项。没有可用项时呈现 Watch Face 诊断页，禁止进入选择模式，保留 PWR 息屏/唤醒。 |
| INT-037 | Assistant 主入口为正常运行且亮屏时的专用 AI 键；当前板以 BOOT 运行时复用为目标，须验证板级可用性。短按唤起 Assistant，已有有效会话时打开原会话控制，不创建第二会话；Quick Settings 提供备用按钮。PWR 保留 INT-004 与硬件长按关机职责；启动/复位时 BOOT 保留下载恢复用途。 |
| INT-038 | Assistant 不保留顶端按住或全局底边上滑触区，底部胶囊只作状态反馈。AI 键不提供业务确认或重放旧操作；音频就绪后才呈现正在聆听。首版不分配 AI 键双击/长按动作，息屏仍由 PWR 唤醒；开机时已按住的键须先释放，不补发 Assistant。 |
| INT-039 | Quick Settings、业务确认或键盘接管输入时，AI 键不抢占且不排队；关闭上层不补发唤起。Assistant 控制面板不进入 App Page 栈，打开时暂停语音并保留会话，关闭不自动开麦；PWR 与原请求身份、期限继续按 INT-004、028、030–032 处理。 |

| INT-040 | Launcher、Quick Settings 与表盘选择的系统控件统一使用黑白中性色，App 自有图标与表盘图像保留内容颜色。Quick Settings 提供 Wi-Fi、静音、亮度滑条及设置入口；开关呈现真实 Owner 状态，失败不得伪造成功。开发者模式位于 Settings，助手备用入口在相应能力接通后提供。表盘选择缩小预览并保留名称、确认提示，状态反馈与 Loading 继续位于底部。 |

系统反馈的视觉及输入规则见 [通用提示与弹窗](09-system-feedback.md)。

旧要求的替代关系：INT-005 → INT-022、INT-023；INT-009 → INT-023、INT-024；INT-012 → INT-026；INT-014 → INT-027。旧 ID 保留在 Git 历史中，不再表示当前产品要求。

## AI Native

| ID | Requirement |
|---|---|
| INT-013 | Assistant 必须调用 Home、Back、打开 Surface、读取 Display State 等语义 Action，不能通过模拟坐标或手势实现系统导航。 |
| INT-015 | Assistant 不得把 Screen Off 报告为离开页面，也不得把唤醒报告为重新启动仍有效的 App。 |
| INT-016 | 涉及高影响设置的 Action 必须在执行前完成相应确认；打开设置页面不得被报告为设置已改变。 |
| INT-027 | Assistant 触发导航后必须遵守与触控和 PWR 相同的 Surface、App Page 栈、Root 无 Back 与失效回退规则。 |

## 非目标

- 手势阈值、动画时长、识别算法和内部页面栈实现。
- 运行时表盘资源安装、通知中心和完整后台调度。
- 规定 Assistant 的视觉形态或输入供应商。
