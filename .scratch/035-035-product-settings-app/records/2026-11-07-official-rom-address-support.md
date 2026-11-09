# ESP32-S3 全32MiB基线：官方一手资料核验

**结论：当前冻结 esptool 5.3.1 的标准 ROM/no-stub（0x0e）路径不能作为受支持的完整32MiB独立阵列读取方案。无需先做 SFDP 设备尝试来判断这条路径是否可用于全32MiB备份。** 这已有同版本官方明确限制依据；不是只凭样本相同推断，也不是借最新版本行为替代冻结版本。当前物理器件完整型号、实际地址别名原因、最终设置仍 UNKNOWN，restorefalse／备份未通过保持不变。

调查 operation `operation-2cf4c2f1d7ac47ee8063c9e0345d4aa1`，owner `codex-01a153ef`／generation2，CPU1、RAM256MiB、disk256MiB、w1。只访问官方网页/官方源码及已有本地文件，无设备API、串口、ROM执行、stub、flash、设置、build、CI、PR或新Agent。本报告不改先前f41f674条件报告或共享记录；由父归档035并运行docs检查。

## 1. 冻结版本与限制是同一条证据链

本地只读 `esptool/__init__.py:36` 标记5.3.1。下载的官方 v5.3.1 `loader.py`、`cmds.py`、`targets/esp32.py` 与当前冻结SDK逐字节相同，三份SHA及安装路径见 `sdk-match.json`。因此下列判断针对这条固定实现，不需要推测系统装的是当前master。官方[5.3.1 release](https://github.com/espressif/esptool/releases/tag/v5.3.1) API记录发布日期为 **2026-06-29 06:34:10 UTC**；注解tag对象 `cae90b189a10a4a694fec350759e47db05256fd4` 指向commit `0d2dfefe029eb48c23ddde61f9118b32d39dc7b9`，tagger时间2026-06-26。API原件、下载头/时间/最终URL均保留，见sources/tag*.json、release.json与retrieval.json。[官方tag对象](https://api.github.com/repos/espressif/esptool/git/tags/cae90b189a10a4a694fec350759e47db05256fd4)

同commit官方文档 `docs/en/troubleshooting.rst` **实际raw行274–282** 明确：访问16MB以外区域需要stub，且目标和Flash型号必须适用；其中必要原文只有：**“ROM bootloader does not support 32-bit addressing.”** 列表包含ESP32-S3和GD25Q256。该段属于一般Flash支持限制，不是只在Secure Download Mode下才成立的段落。[固定版本原文及行号](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/docs/en/troubleshooting.rst#L274-L282)

**适用结论：** 对当前标准no-stub路线，可以静态判定“不是官方支持的全32MiB方案”；不用再用相同稀疏读或SFDP来证明它受支持。此处不声称所有可能的寄存器直驱/自定义读取实现都在物理上不可能；那些是不同机制，当前没有准入、实现或设备动作。

## 2. 0x0e 的32位主机字段不等于32位阵列地址

| 固定官方源码 | 事实 | 适用边界 |
|---|---|---|
| [loader.py:309,1593–1598](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/loader.py#L1593-L1598) | no-stub走read_flash_slow，命令为ROM-only0x0e | 不经过stub的扩展读取路径 |
| [targets/esp32.py:390–415](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/targets/esp32.py#L390-L415) | 每块最多64B；offset和length用两个32位小端字段传送 | 证明UART/USB命令封装宽度，不证明ROM内部SPI阵列事务的地址宽度；不是ROM反汇编 |
| [cmds.py:1808–1818,1850–1860](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/cmds.py#L1850-L1860) | 读写前应配置Flash参数；对非适用stub路线且size>16×1024×1024发出限制提示 | 当前S3/no-stub不属于stub豁免；RAM size参数不会因此成为完整32MiB支持证书 |
| [loader.py:1827–1856](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/esptool/loader.py#L1827-L1856) | SPI_SET_PARAMS配置ROM RAM中的flashchip结构 | v4合法ACK只证明接受该配置，不解除上述ROM地址限制 |

作为旧2MiB失败的补充官方语义，同版[Serial Protocol raw行144](https://github.com/espressif/esptool/blob/0d2dfefe029eb48c23ddde61f9118b32d39dc7b9/docs/en/advanced-topics/serial-protocol.rst#L144) 将ROM错误09定义为SPI读取失败；这比“传输超时”更准确，但仍不指定失败的内部原因。同文行374要求Flash命令前SPI_ATTACH/SPI_SET_PARAMS；不能把这些配置的缺失直接证明为旧status0109的唯一原因。这里仅补静态语义，没有重复解码原raw。

## 3. GigaDevice：存在匹配ID的原厂几何资料，但不能唯一确认实装

原厂 [GD25Q256E产品页](https://www.gigadevice.com/product/flash/spi-nor-flash/gd25q256e) 提供 **DS-00526-GD25Q256E-Rev1.3**，页面发布日期 **2026-04-09**；[原厂PDF](https://download.gigadevice.com/Datasheet/DS-00526-GD25Q256E-Rev1.3.pdf) 页脚为 **April2026**。本次直接下载并查看了ID表页面，不依赖第三方抄录。

| 原厂PDF位置 | 事实 | 对已保存0x1940c8的含义 |
|---|---|---|
| 第4页 Features、第9页阵列范围 | 256Mbit／32MByte，最大地址0x1ffffff | 该具体型号的标称阵列为32MiB |
| 第22页 TABLE OF ID DEFINITIONS | RDID9FH对应C8、40、19 | 与esptool保存整数的低字节顺序C8/40/19一致；有匹配的一手型号资料 |
| 第26页§7.8、第35页§7.21 | 数据读取有3/4字节地址形式；默认24位，进入4字节模式改变地址长度 | 器件具备更宽地址机制，不等于S3 ROM0x0e会使用该机制 |

**未证事项：** 只有3字节JEDEC ID不能从本资料唯一确认当前器件就是E修订、某封装/后缀或某份BOM；没有新的实物/SFDP测量。原厂4字节指令/模式的存在不授权发送这些命令，也不提供当前ROM读取链的绕过方案。当前只能说“ID与原厂256Mbit资料一致”，不能升级为本设备物理容量或备份完整性实测。

## 4. Waveshare：正确板型是1.75C，公开资料不等于当前器件BOM

固定仓库 `firmware/README.md:11,23` 的selector为 `esp32_s3_touch_amoled_1_75c`。Waveshare[1.75C官方文档](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C) 标称外接32MB NOR Flash；页面未提供可核验的首发日期，本次只记录抓取时间，不能伪造发布日期。无C的1.75页面写16MB，是另一型号，不用于当前selector归因。

由[官方Resources页](https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C/Resources-And-Documents)链接的[原理图](https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/blob/f0b12a22a98ca6b8ace2abe03c7cca19a63aac77/hardware/schematic/ESP32-S3-Touch-AMOLED-1.75C-schematic.pdf)第1页标题为1.75C，Flash U2却标 **XM25QH128DHIQT**；已实际查看整页及局部，保留PNG。官方仓库此文件最近提交为 `f0b12a22a98ca6b8ace2abe03c7cca19a63aac77`，日期 **2026-10-17 04:11:29 UTC**（移动文件的提交，不等于板卡设计/量产日期）。公开原理图没有给出与当前MAC/序列号绑定的GD25Q256实装记录；不能拿它覆盖保存的RDID，也不能从公开图判断本设备更换/批次/装配历史。[官方文件提交元数据](https://api.github.com/repos/waveshareteam/ESP32-S3-Touch-AMOLED-1.75C/commits?path=hardware/schematic/ESP32-S3-Touch-AMOLED-1.75C-schematic.pdf&per_page=1)

## 5. 对下一步的约束

- **应停止的无意义尝试：** 为了“让当前标准ROM/no-stub0x0e支持完整32MiB”而先做SFDP或再跑相同短读／完整盲读。上述同版本官方限制已足以否定其作为受支持备份方案；SFDP只能提供器件参数，不能让该ROM路径获得缺失的32位地址能力。
- **可保持的独立事实：** 官方1.75C标称32MB、保存ID匹配原厂256Mbit资料、固定SDK有明确限制。它们相容于一个32MiB器件搭配受限ROM读取路径，但这仍是解释框架，不是本设备别名根因实测；物理器件身份/当前地址映射细节保持UNKNOWN。
- **后继范围：** 若以后要取得完整可信基线，先经新的明确范围决定选择并独立审查一个确实支持高地址的读取方案，再重新准入设备任务。官方提到stub不是本次允许加载stub；原厂指令不是本次允许改地址模式；本报告没有提出可立即运行的设备命令或工具修复。
- 原完整32MiB双读、全范围coverage和raw/status、独立review/backup、身份／数据保留／预检／回退及预算门槛不变。C仅退役旧预约；最终设置UNKNOWN、restorefalse、旧失败及f41f674原调查保持原样。不能以32MB型号标称替代任何这些门槛。

## 检查与限制

原源下载及版本API在 `sources/`；每次URL/状态/抓取时间/HTTP头/文件SHA在retrieval.json与metadata-retrieval.json。最初受限shell DNS失败原样保留；经授权只对官方域名下载成功，没有设备地址访问。`sdk-match.json`证明3份冻结实现与官方tag相同。PDF提取与实际表格/原理图查看支持页面引用；首个ID页渲染有fontconfig警告但最终退出0，生成表格图清晰可读。

原有raw未再次解码或复制，SDK/源码/共享tracker未修改。只做静态与普通官方网络研究，没有运行esptool/serial工具，没有新设备attempt。当前并未证明恢复或备份通过。检查结果、原源SHA与已等待进程清理见manifest.json；本地资料总量远小于256MiB预算。父负责归档与operation释放。
