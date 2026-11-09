# 单次标准stub双32MiB备份：最终用户范围材料

状态：**决定材料，不是执行批准；当前NO_DEVICE_GO**。技术、闭包与原范围草案已经不同作者联合审查为MATERIALS_PASS，原严格恢复合同仍NOT_READY。本文落实SFD精度条件及Tech Lead定稿；用户实际答复另存记录，不回填本文件。没有新设备预约、代次、token或运行入口，不复用gen11的C授权。

已审输入：[固定技术事实](2026-11-07-standard-stub-technical.md)、[诚实闭包缺口](2026-11-07-standard-stub-closure-feasibility.md)、[联合审查](2026-11-07-standard-stub-joint-review.md)。联合报告SHA256 a2eea8249c56b5a525d15623826db282083f620e594f3f0aadc66ba98810b5aa、manifest b77b747fac2b803e0493089df0cd8fc89e71b67a1ae0856197782d3241c99b57。定稿依据GOAL-STUB-MATERIALS-PASS-TL-FINAL-SCOPE-QUESTION-20261107。

## 可比较选择

| 选择 | 当前可做 | 不能声称的结果 | 所需新决定 |
|---|---|---|---|
| A：保持原正常恢复合同，暂不实机 | 继续源码／发布及离线支持、退出能力补证 | 没有32MiB备份；当前五项完整恢复条件不可证明 | 无设备新授权；继续NO_DEVICE_GO |
| B：仅批准下一次诊断任务的条件范围 | 批准后可实现并独立审查固定第一方standard stub读取包；所有前检通过才允许单次双32MiB采集及下述复位／结束 | 不是原正常restore成功，不证明重启及最后关闭串口后的最终设置／数据相等／运行态，不授权刷写或后续任意任务 | 必须明确批准RAM代码运行、限定RTC／RTS复位、副作用及仅本新任务的UNKNOWN结束语义；当前尚未批准 |

B不是把旧C换名复用。现有正常recover仍要求原恢复条件，不支持将false／UNKNOWN伪成成功；若选择B，必须另行实现、固定并独立审查**仅绑定这个新任务**的结束规则和审计回执，不增加通用跳过接口或恢复039机制。

## B的单次技术范围（提案，不是可执行命令）

- 同一设备espocket-s3-a0f262e30b68、当前协调owner2，仅下一次诊断；准入时必须仍是已知released状态并绑定当时唯一新generation／operation／token。任何身份、代次、源码、权限或占用漂移拒绝，不能借原gen11 token。
- 精确冻结esptool5.3.1、已与官方资产digest匹配的ESP32-S3 v2／v1.0.0标准stub及其来源。Host只向技术报告列出的text／data范围载入该固定代码并跳转一次；不得把7908字节声明成全部RAM副作用边界，BSS终点及opaque ROM attach边界未完全证明，必须如实保留并在实施前明确审查准入条件。
- 只允许已审身份／安全信息、RDID、必要SPI attach／RAM几何配置、固定RAM载入、READ_FLASH D2及其ACK／MD5。安全状态不支持或未知则不加载stub；不得使用force、旧no-stub读取回落、其他stub版本、自动重连、擦除、flash编程、eFuse写或地址模式变更。不得使用SDK run()发FLASH_BEGIN0作为退出捷径。
- 两个完整0..0x1ffffff读取pass；每pass32个顺序1MiB RPC，总64个，每RPC实际4096B decoded payload、最坏8194B SLIP线上数据帧、inflight1、ACK及MD5保留；16B decoded MD5在线最坏34B，不能用4096／16当线上上限。所有raw/status必须保留。单FD完成两个pass，不在中途重启App；独立SHA256、完整coverage、两镜像字节相等及多样非均匀高低址非别名证据均须实际成立。缺失见证、短读、错误、身份／pin漂移立即停，不填高半区、不改成16MiB、不追加盲重试。
- SDK原方法没有总deadline；新包必须另经Host控制及独立审查验证：本最终材料选每RPC最多30秒（替代技术材料中60秒提议，不同时使用两值）、每pass最多900秒、两pass最多1800秒，清理另留120秒，总窗口不超过2100秒；串口单次等待须服从剩余总时间。这里只是待审硬上限，不能用作实测耗时或现成可执行性保证。
- 候选分类RX136／TX3／images67／coverage2／Other43MiB合计251MiB、硬总256MiB。保留所有相关旧payload／失败／immutable记录及新raw、两镜像、cleanup reserve；实施前必须逐路径实测完整预算，不以算术替代PASS或静默排除旧载荷。只存两份完整镜像，不产生第三份备份副本；以不可变manifest引用，私有目录／文件0700／0600，不上传PR或云CI。

## 允许复位候选与采样时刻

复位候选仅适用于新任务已实际核验的S3非USB-OTG分支；不能仅凭板名推定。禁止用户custom reset策略，rtscts／dsrdtr／xonxoff等硬件／软件flow control必须显式关闭；open／close及RTS／DTR线请求顺序、值和API结果必须固定、记录，不承诺物理线状态全不变。固定SDK该hard_reset候选包含RTC 0x6000812C、value0、mask1清FORCE_DOWNLOAD_BOOT及对应RTS序列；RTC异常会被SDK忽略，方法return不证明位清除、实际复位或正常启动。新包必须逐步记录并核验实际host RPC／register tuple及确认，RTC清位异常、ACK不明或结果未证即停并保留占用，不得因SDK吞异常继续RTS。受审私有单任务入口必须逐步失败即停，不能把SDK整体return当成功；不准任意custom序列。只准一次受审的相同操作序列，不引入任意custom配置或fallback；禁止soft_reset、RUN_USER_CODE／FLASH_END TODO或SDK run()的FLASH_BEGIN0退出捷径。若接口分支、line动作或控制方式不能核实，保持NO_DEVICE_GO。

T0只能实测当时normal hello／snapshot所暴露信息，不能臆造关键settings读回。T1／T2是App停止、stub读取时的完整镜像采样点；备份结论仅对该点成立。T3若复位并启动正常App，正常hello只证明该采样时刻所报告身份／版本标签与约定是否匹配，不能当作重启后的全镜像SHA或最终NVS相等。T4最后关闭串口也可能改变RTS／DTR并再次复位；因此T3不是最后关闭后的正常态证明，final_runtime_mode_after_close、最终设置及post-close／postboot数据相等都必须保留UNKNOWN。App可能自主持久化；不得承诺最后仍是正常App或RAM／寄存器全不变。后续刷写仍须原新鲜性、完整读回／备份、独立核验、数据／预检／回退门槛，不因本次采集降低。

## 新任务结束矩阵（必须由用户明确批准，不能现在使用）

| 实际结果 | 可记录的真实事实 | 预约处理候选 |
|---|---|---|
| 采集及独立完整验证通过，约定normal hello在最后关闭前已实测匹配，受审RTC／line动作未越界，全部Host／串口／原生清理已证明 | readback_verified_at_T1_T2=true；normal_hello_observed_before_close=true；final_runtime_mode_after_close／final_settings／postboot_data_equality=UNKNOWN；restore_ok=false；产品／物理验收false | 仅在新任务专属语义获批、实施并独立复验后结束该预约，单独记录诊断结束且未知；不是recover／restore成功 |
| 采集失败或验证不通过，但约定normal hello在关闭前与全部Host／串口清理均已证明，RTC／line动作未越界，且没有越界动作 | backup_verified=false、失败与UNKNOWN全部保留；restore_ok=false | 只有用户同时明确允许这一失败分支时，才可按同一新任务专属语义结束；否则保持待恢复 |
| normal hello失败／身份漂移、RTC清位ACK不明、受审line调用异常／缺记录或越界、实际越界或任何进程／串口／原生占用不能核实 | 不能假造正常态或cleanup成功 | 保留占用和失败，停止新增动作，按另行批准的恢复范围处理；不预设再次C或自动释放 |
| 前检未启动设备命令 | 准确区分未创建进程、未打开串口与未发设备命令 | 仅可使用新包明确审查过的“未执行”收尾；不能把未执行记作五条件通过 |

合规最后close后的板级运行态UNKNOWN是本文明确披露的观测边界，不得改称已恢复正常；受审line调用报错、缺记录或偏离顺序则必须保留占用。

没有请求截图或注入输入时，相关项只能按真实适用性记为未获取／不适用，不能填五个true。host_cleanup_verified与normal_runtime_settings_verified必须分开；任何新结束回执必须保留实际采样点、未证项及restore_ok=false。

可行的当前替代方案是A，继续不触设备。仅留在ROM／stub不复位、外部reader或增加正常态设置读回能力都没有现成受审的完整交还方案，不能在当前材料中标为ready；需另行具体方案与范围决定。此处不推荐购买硬件，不实施新协议或固件功能。

## 联合复验与最终决定前的限制

联合复验应分别判断：官方读取支持事实、实际RAM／SPI／复位边界、预算和deadline是否只是提案、原五条件为何仍不满足，以及上述B是否完整呈现了新的一次性例外与失败保留占用。PASS材料不等于Device GO。若仍有不能用新范围诚实容纳的缺项，应明确NOT_READY，不能为得到执行许可弱化条件。

用户问题已由Tech Lead定稿，应只在实际执行聊天取得一次直接答复，避免跨聊天审批可见性导致重复确认。用户答复前不得写可运行新入口或触设备。选择B后也必须先完成单任务实现、Host控制与独立审查，以及预算／时限／SDK／身份／占用等全部前检，材料PASS本身不构成Device GO。

## 唯一用户决定问题

是否批准这一次设备备份方案？先实现并独立审查：让固定的官方读取程序临时在内存运行，保持连接完整读取两遍32 MiB并独立校验，然后仅按已审方案重启、核对正常启动和串口／进程清理；不刷写或擦除固件、设置。重启时应用可能自行保存数据，最终设置是否完全相同仍记“未知”，恢复不记成功。只在正常启动、身份和全部清理均实证通过后结束本次预约；读取失败也适用，任何启动／身份／占用不明则保留预约。此次批准仅覆盖随后绑定的一个新任务及其结束规则，不覆盖刷机或其他任务。

- 批准单次备份方案（推荐）
- 维持原条件，暂不操作设备
