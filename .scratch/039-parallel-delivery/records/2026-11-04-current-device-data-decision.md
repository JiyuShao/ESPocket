# 2026-11-04 当前设备数据差异决定材料

旧单份缺失报告例外及旧宠物进度批准继续有效，不再重复请求。此材料只涉及本次新读回发现的实际数据变化；当前未放宽验收、未回写或删除设备数据，未释放预约。

固定新 NVS SHA256 `5f3aa09180d95e0fe090ae70ba8aedbdb145f783cd4b2aeeb0e6f39fe369e702`，来自同设备 gen2 受管 restore attempt `device-attempt-afd3c2d652944e4895fbe75544ed720c`。原始记录 SHA256 `08db7d8fada7bd682e1306f410865b0667c2d1affc4f91637dd7a4cb8afc17f4`。16项偏好一致，但不能证明其他持久数据恢复。

离线分类已确认：新增12项 NimBLE entry 对应6个非空逻辑 blob，其中包含有效持久配对 security 数据，并非空 metadata。尚无证据关联到具体用户配对动作，不能把6个对象称为6台电脑。PHY逻辑payload均1904字节但154字节改变，启动日志有重新保存校准记录，不能只归一化chunk表示就通过。Pet当前ID54，record54.day1→16、133.day15→16、143.day1→17，不等于旧固定例外的字节。

若用户决定保留当前状态，后继仅接受上述固定读回内明确列出的逻辑对象／摘要与精确Pet差异，保留原基线和全部失败；不通配放过新的bond、其他偏好或其他数据漂移。先形成有界比较输入及真实入口回归，再独立复验新鲜读回、expected hello、最终Home/display/input、截图释放、串口和进程闭包。之后才能沿当前标准受管restore→recover合法释放；不把旧UNKNOWN改成成功，不擦除、不回写NVS。若用户暂不接受，当前预约保留，继续独立离线开发和发布。

脱敏来源分类 `/private/tmp/espocket-gen2-restore-classification-final-20261104.json`，SHA256 `940866cf07f8f1f08553ab61d1ea12f326734bd75c195ab0f0d30fef579a123d`；闭合报告 `/private/tmp/espocket-gen2-restore-closed-summary-20261104.json`，SHA256 `3b408bc24d72cc44bb3eef28d6e721dd3acd33fc6b32d61812eb9f27aea0430f`。材料不披露密钥或peer地址。

用户已明确答复「保留当前数据，继续验证后解锁」。该决定接受本材料固定新快照中逐项列明的蓝牙配对、PHY 校准及 Pet 差异；其余偏好和未列明数据变化仍须拒绝。旧缺失报告及原 Pet 范围的批准继续有效，不再重复询问。Orchestrator 继续形成有界比较输入、真实入口回归、独立复验和同一预约下的新鲜恢复验证；通过后沿既有受管 recover 入口合法释放。当前尚未执行新恢复或释放，原失败和 UNKNOWN 保留。


## 已批准字段的正常轮换解释与后继验证

新一次受管读取 `device-attempt-b52e2219da5c4fd7bc3f56a52dbd7601` 按原固定比较器失败，失败不回填。离线分类确认16项偏好、6个配对逻辑blob、PHY及Pet全部records/version/order一致，仅 Display.On 由0到1、Pet current_id由54到94。固定镜像对应源码及真实编译探针证明：熄屏边沿和30分钟轮换均能精确产生54到94，restore本身不会轮换；历史日志不足以判断本次是哪条正常路径。94的record已存在，未新增或更改进度。证据 `v2/evidence/pet-source-analysis.json` SHA `a3a125072973b7aa4efa877b0cfbeff176852c39df54004eb3f794b436b25812` 位于 `/private/tmp/espocket-device-current-data-recovery-20261104/`。

Display.On 沿原严格比较器已有 `agreed-display-state-separate-verification` 与原恢复计划的最终Home/display独立验证语义处理，不冒充持久偏好恢复。父协调者解释并落实用户多次已批准保留“宠物选择／进度”和本轮“保留当前数据”的决定：同一个 current_id 字段的正常轮换不再次请求数值变动许可。该字段仍受固定镜像asset清单和批准快照中已存在record的双重限制；其余Pet字段、records、day、顺序及版本必须与批准快照完全相等。此为已批准字段范围的常规实施解释，不将用户原话改写为新的泛化授权；若出现新的record/day、asset外ID、配对、PHY、偏好或其他数据变化，仍失败并保留具体事实。

新v3比较器、真实入口负控制及独立复验完成前不重试设备。成功后仍须全5项恢复条件、最终运行态、关闭串口及fresh进程闭包，经当前标准recover入口释放；旧UNKNOWN和缺失例外原样保留。


## Cycle3 新增两处宠物日记录

新restore保留FAIL，仅id1.day1→18与id4.day7→17超出旧固定范围，其余逻辑数据相等。已准备[持续进度规则提案](2026-11-04-pet-progress-retention-continuation-proposal.md)，尚未批准或实施，不重复询问旧缺失报告、配对或既有选择例外。预约仍保留recovery，独立完整检查继续。


用户随后批准「同意持续保留正常宠物进度，验证后解锁」，取代旧Pet其他day固定相等条件；按[持续规则](2026-11-04-pet-progress-retention-continuation-proposal.md#用户决定)实施。旧配对／PHY／偏好严格校验及原始失败不变。


2026-11-04 08:46:25Z 实际接续：持续正常宠物进度规则完成独立负控制与当前 ROM 读回核验，成功受管恢复 e9d1a005 的不可变报告及全部21项输入／产物指纹由父复核；标准 recover 已消费成功 attempt 并释放 generation5 预约／operation。当前数据下限更新为 `/private/tmp/espocket-user-bugs-cycle3-progress-v3-20261104/restore-artifacts/current-nvs.bin`（SHA `11a416b7d1548cdea0e5fff179280ef98c06d9ed4193dda5c0defd6f29ccb459`），后继验证不得回用更旧下限接受倒退；正常增长仍按固定 firstUTC、新鲜读回 UTC 和源码上限验证。原缺失报告例外、配对／PHY 保留及原 UNKNOWN 不变，不再为正常进度逐值询问。
