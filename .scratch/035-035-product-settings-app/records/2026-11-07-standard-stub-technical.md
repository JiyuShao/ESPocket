# 支持的ESP32-S3/GD25Q256标准stub读取：技术提案

**状态：OFFLINE_PROPOSAL_ONLY / NO_DEVICE_GO。** 固定版本有官方支持的高址读取技术路径，但本包不宣称已具备受管执行入口、完整预算前检或可证明的正常退出。必须与另一作者的退出可行性材料一起交SFD独立review，再由TL取得精确实机范围决定；不能先加载stub，不能预设再次C退役。

范围为operation-f959cc0058da4e01ad00e177e16dbc4c，owner codex-01a153ef、generation2、CPU1/RAM256MiB/disk256MiB/w1。仅静态源码、元数据及普通官方网络阅读；没有运行esptool/serial、设备API、ROM/stub、flash、build或新Agent，也没有改SDK/共享源码/原调查报告。

## 1. 支持前提与固定来源

复用此前官方资料包 `/private/tmp/espocket-baseline-official-source-research-1107`（report SHA105653c4…、manifest9057e7d2…），不重复ROM盲读研究。固定esptool **5.3.1**，commit **0d2dfefe029eb48c23ddde61f9118b32d39dc7b9**，官方release2026-06-29。同版[限制文档raw274–282](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/docs/en/troubleshooting.rst#L274-L282)要求stub、适用S3目标及GD25Q256等型号。它不授权本次设备执行。

选定**v2标准NOR stub、无插件**：SDK loader.py170–198默认先找目录2再1；proposal只允许目录2精确文件，不接受静默legacy fallback、环境变量替换或已在运行但来源不明的stub。[固定loader选择规则](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/loader.py#L170-L198)

本地 `esptool/targets/stub_flasher/2/esp32s3.json`、[官方esptool同版JSON](https://raw.githubusercontent.com/espressif/esptool/v5.3.1/esptool/targets/stub_flasher/2/esp32s3.json) 与 [esp-flasher-stub v1.0.0 release资产](https://github.com/espressif/esp-flasher-stub/releases/download/v1.0.0/esp32s3.json) 的官方asset digest完全一致：

`eefc2fc988afdc6ee77e93650f0ee5d6374cbb349b3daf205ce5e5e2c009e863`

stub release发布日期2026-06-05；源码tag解析到 **4019de22c409477740814903ecf7d868fc658cba**，其git tree固定esp-stub-lib submodule为 **591ad275a029fdd4fea6ecf7a83ca02f973a3f4b**。官方release/API/tree、两个源码归档与相关文件SHA均保留。未重编译，不能把源码审阅说成自行完成可复现构建。[官方release](https://github.com/espressif/esp-flasher-stub/releases/tag/v1.0.0)

适用范围要求未来新鲜核对S3、已知USB-Serial/JTAG路径、相同硬件ID及JEDEC0x1940c8、非Secure Download Mode、Secure Boot/加密状态与已审原范围一致。不支持、未知、身份漂移或stub被禁用即停止；不走force/no-stub/legacy/插件/擦写fallback。cmds.run_stub在安全状态不支持时可能返回原ROM对象，不能只凭函数返回无异常认定stub已经运行。S3 Secure Boot分支还会改ROM RAM读函数指针并借0x0e执行跳转；**本提案不包含该分支**。[cmds.py2456–2506](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/cmds.py#L2456-L2506)、[loader.py1381–1431](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/loader.py#L1381-L1431)

## 2. 精确RAM载入与执行边界

静态JSON/base64解码结果见static-analysis.json（没有import或执行stub）。区间均为左闭右开。

| 段 | 实际字节 | 载入范围 | 解码字节SHA256 |
|---|---:|---|---|
| text |7644|0x40378000–0x40379ddc|d0f85e42389e8f5fba03e47444d9fab43e59c2dcd6649059fb22ab69c54f5cdd|
| data |264|0x3fcb2dbc–0x3fcb2ec4|2e3e3dfd8d7e9f7f9571618b4a1b8b116652a75715f819f46d21d9f481daba28|

entry为 **0x40379474**。BSS从 **0x3fca0000** 开始；JSON没有BSS_end或完整stack水位，精确总RAM写入范围为UNKNOWN，不能声称仅7908B副作用。链接区域为IRAM[0x40378000,0x40390000)96KiB、DRAM[0x3fca0000,0x3fcc8000)160KiB；这是链接容许范围，不能冒充所有实际写入的精确末址。入口会清零BSS，读取过程使用栈上4102B数据缓冲和MD5上下文；ROM/传输/栈还有额外RAM与寄存器副作用。[S3 linker](https://github.com/espressif/esp-flasher-stub/blob/4019de22c409477740814903ecf7d868fc658cba/src/ld/esp32s3.ld)、[common linker](https://github.com/espressif/esp-flasher-stub/blob/4019de22c409477740814903ecf7d868fc658cba/src/ld/common.ld)、[main.c27–50](https://github.com/espressif/esp-flasher-stub/blob/4019de22c409477740814903ecf7d868fc658cba/src/main.c#L27-L50)

对已知USB-Serial/JTAG路线，SDK RAM block为6144B：text分6144+1500B，data264B；两次MEM_BEGIN(0x05)、三次MEM_DATA(0x07)、一次MEM_END(0x06)进入固定entry，随后必须保存并严格核对OHAI。ROM MEM_END的短超时错误可能被SDK忽略，所以不能把该调用返回当完成证明；以真实握手/原raw/状态共同判断。RAM块checksum不是完整的在片加密代码证明。USB-OTG会改成2048B块，不在这份已知连接范围内自动替换。[loader.py1037–1094,1434–1442](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/loader.py#L1037-L1094)

JSON内虽有nand插件元数据，plugins=[]时不patch数据、不上传插件段；插件入口不在此次范围。

## 3. 启动、读取、状态副作用

入口调用flash_init(NULL)、flash_attach(0,false)，识别传输并初始化时钟/传输，再发送OHAI、进入无限命令循环。NULL state不保存可用于完整恢复的先前Flash/SPI状态；正常完成读取仍留在stub，不自动回App。Flash init根据内部ID计算size，>16MiB设置large_flash_mode；未知ID有target最大容量fallback，且main忽略init返回值。因此OHAI本身不是器件几何、成功初始化或完整备份证明，不能接受未知ID自动推定容量。[main.c27–77](https://github.com/espressif/esp-flasher-stub/blob/4019de22c409477740814903ecf7d868fc658cba/src/main.c#L27-L77)、[lib flash.c70–146](https://github.com/espressif/esp-stub-lib/blob/591ad275a029fdd4fea6ecf7a83ca02f973a3f4b/src/flash.c#L70-L146)

大Flash读取走lib的专用 **0x0c / 32位阵列地址 / 8dummy / MISO**，每次底层片段16B；该读取分支没有调用WREN或B7H进入四字节模式，`is_write_erase_operation=false`。原厂GD25Q256E Rev1.3 April2026表/§7.9描述0CH的四字节地址读；这是适用技术依据，不是当前实物后缀测量。仅凭本路径不能确认本次物理无别名，仍须独立证据。[lib flash_4byte.c60–75,215–232](https://github.com/espressif/esp-stub-lib/blob/591ad275a029fdd4fea6ecf7a83ca02f973a3f4b/src/target/common/src/flash_4byte.c#L60-L75)、[opcode定义34](https://github.com/espressif/esp-stub-lib/blob/591ad275a029fdd4fea6ecf7a83ca02f973a3f4b/src/target/base/include/private/flash_commands.h#L34)、[原厂PDF第19/26–27页](https://download.gigadevice.com/Datasheet/DS-00526-GD25Q256E-Rev1.3.pdf)

**不能保证所有内部无副作用：** ROM attach/config/ID更新是外部ROM调用，本包没有其完整实现证明；没有足够依据保证其所有Flash状态寄存器/WEL/保护位绝不变化。已审的显式读取分支没有program/erase/WREN，不等于已证明整个启动传递调用链无Flash状态变化。S3初始化可改变SPI USER/时序/cache/ROM数据指针，USB路线有clock-init；带OPI状态恢复的其他分支还出现WREN/WRCR2，不属于本次已知quad/GD25 NOR路线，不能放宽为OPI或通用器件。若用户要求“所有Flash状态位绝对不变”的保证，当前资料不满足，不能用CLI的read-flash名字作替代。[lib S3 flash.c377–428](https://github.com/espressif/esp-stub-lib/blob/591ad275a029fdd4fea6ecf7a83ca02f973a3f4b/src/target/esp32s3/src/flash.c#L377-L428)、[common flash.c127–152](https://github.com/espressif/esp-stub-lib/blob/591ad275a029fdd4fea6ecf7a83ca02f973a3f4b/src/target/common/src/flash.c#L127-L152)

正常reset/boot可能导致App自主持久化或Pet进度，最终设置不可从本报告推导。源码FLASH_END的reboot分支为TODO；RUN_USER_CODE直接return并TODO WDT reset；main末尾deinit不可由无限循环自然到达。**不能靠这些命令名承诺回App。** 本包不编造退出路径，必须等待独立退出可行性材料，且不预设再次C退役。[handler.c381–391,965–971](https://github.com/espressif/esp-flasher-stub/blob/4019de22c409477740814903ecf7d868fc658cba/src/command_handler.c#L381-L391)

## 4. 实际读取RPC、校验与deadline缺口

- SDK `READ_FLASH=0xd2`载荷为四个32位小端字：offset、length、packet_size4096、max_inflight64。stub先回命令状态，再传无命令头的raw SLIP数据；**此stub把max_unacked_packets硬置1**，不是64包真并发。每包host回4B累计已收字节数ACK；全部数据确认后stub发16B原始MD5。stub内部对齐读取到4B；完整窗口按4096/1MiB对齐可避免边缘补齐歧义。[SDK loader.py1596–1633](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/loader.py#L1596-L1633)、[stub handler.c701–792](https://github.com/espressif/esp-flasher-stub/blob/4019de22c409477740814903ecf7d868fc658cba/src/command_handler.c#L701-L792)
- SDK用`data += p`累积整份数据，最后核MD5；CLI返回后才写输出文件，不能称为已验证的流式落盘/有界保存。MD5只核该RPC传输内容，不证明地址无别名或独立SHA。原ROM76B response decoder不能拿来直接解析4096B raw stub帧。
- 当前默认control timeout3s、serial-write timeout10s、ROM MEM_END0.2s；host读循环每包设3s，**没有完整RPC总deadline**。stub等待ACK的循环没有全局超时；底层10ms wait-ready并不覆盖所有ROM调用/硬件busy等待。host到时停止不能保证设备离开stub或恢复，必须与独立退出合同相接。
- 提案要求后继受审collector以不超过1MiB窗口运行标准D2 RPC，严格bounded SLIP/raw capture/计数/状态、单帧4096上限、MD5帧16B、ACK单调且精确、无重复／自动重试。每窗口增量落盘并计算独立SHA256/coverage，窗口MD5验收后才标该区间complete。此处只有要求，没有编写可运行collector或改SDK。
- **拟议的明确上界**（待review/用户决定，不是现代码已实现）：upload/握手≤60s，单window≤60s、单帧≤3s，双pass总read窗口≤1800s，独立正常退出预留≤120s；总预算不可通过持续收到少量数据续期。实际USB吞吐能否在该预算完成UNKNOWN，慢则失败而不延长/换波特率/重连。read timeout必须进入已获准且可证明的退出流程，不能直接把held状态释放。

## 5. 256MiB预算与完整双读证据

两个32MiB镜像新增64MiB；4096B包共16384个。最坏每字节都需SLIP转义时，新数据RX **134250496B**（128MiB+32768B分隔符）；64个1MiB RPC的MD5帧最坏2176B；ACK TX最坏163840B，加RAM加载、控制与退出raw仍须分别设明确cap。数字是字节级算术，不是实机峰值测试。

可供TL审查的一种**未生效类别重分配**：RX136、TX3、images67、coverage2、Other43MiB，共251MiB；hard256不变，并在Other内保留至少1MiB终态记录。它为旧2MiB前缀+新64MiB镜像留1MiB allocation margin，也为旧失败、后续metadata和独立审查留空间。原146/22/66/2/15分配没有在本次修改。本包不是预算PASS：未来准入必须完整重计所有旧raw、失败/immutable attempts、当前Other、源证据引用/副本与APFS实际分配，含新日志和退出预留；超任何类或总量即前检失败/停止，不删旧载荷。新payload宜硬限RX130MiB、TX1MiB（含各自控制/退出份额），其余由真实旧载荷占用后检验是否装入上述总类；不能因平均转义率低作乐观保证。

RAM方面，1MiB窗口避免把两份32MiB和SDK拼接瞬态同时驻留；raw/decoder/digest用有界小缓冲，独立复验也必须分块而不全量复制。整个父/子进程合计256MiB、磁盘251/256边界尚待具体collector与host负控/实际资源监测证明；本次只算术验证，不做build或设备性能测试。

完整条件不能减少为短样本：A/B各覆盖[0,0x2000000)、字节数/窗口顺序/raw帧/status/ACK/MD5完整，分别独立SHA256并逐范围比较；两份镜像、所有partial失败、raw及coverage原样保留。按正常App停在ROM/stub期间的两pass并不能替代最终正常态设置证明。多样非均匀高低址witness从完整镜像取证，例如0x60100/+16MiB、0x60140/+16MiB及其他内容丰富区；必须至少有经独立review认可的不相等对。全为相同/均匀只可记UNKNOWN，不能修改Flash制造差异。支持的32位路径静态证明+实际多点非alias证据+全双读缺一不可；MD5相等也不能独自承担地址独立性。

## 6. 给用户决定的一次性序列（仅声明，不是脚本）

1. 先联合接受本技术材料和独立退出/正常态证明材料，再由TL取得精确新授权。前检新设备预约/fence、原identity/security、固定源码/JSON/hash、无插件、完整保留预算与退出责任；旧C/token不可复用。任一未知必要项拒绝执行。
2. 单一已知USB-Serial/JTAG连接进入ROM，保存真实identity/security响应与UTC/monotonic；如果已发现未知来源stub则停。仅按表中RAM范围/块数发送MEM_BEGIN/DATA/END，严格收OHAI，不执行Secure-Boot函数指针分支、不采用legacy fallback。
3. stub态再次核对精确identity；仅NOR默认attach/固定RAM参数相关控制与标准D2读取/ACK在范围。按32个1MiB窗口完成A，再从0开始完成B；零自动retry。不得发送program/erase/Flash-BEGIN/压缩写/加密写、eFuse、安全设置、WREN/WRSR/EN4B自定义指令、插件、force或no-stub回落。
4. payload/status/hash/count/budget/deadline/identity错误立即停止新读取，保留新attempt/partial/raw，交给**事先独立审查且已授权的退出路径**；无该路径则根本不准入stub阶段。不能把失败再当C退役预先获批。
5. 全双读、独立验证、地址证据与原数据/回退门槛均满足后，仍须独立退出证明和正常态真实设置/显示/input条件；本技术报告不替另一作者证明hello或最终设置。没有通过前，不记backup/restore/product/physical PASS，不刷机。

待决边界包括ROM attach的完整内部Flash状态副作用、精确BSS/stack实际范围、符合原门槛的collector实现/绝对deadline、全保留预算与独立退出/最终设置可满足性。**标准stub能读取高址的事实不会自动消除这些边界。**

## 验证与产物

`analyze_static.py`仅用pathlib/json/base64/hashlib/math核对官方asset digest、冻结JSON与精确段值及预算算术，raw exit0；无esptool/serial导入或执行。SDK/原源行号/hash在source-hashes.json及源归档，提案参数在static-analysis.json；另有原始官方下载/API链。所有子进程均等待，未创建设备attempt或自行释放operation。父归档/review/用户范围决定后才可能另派设备任务。
