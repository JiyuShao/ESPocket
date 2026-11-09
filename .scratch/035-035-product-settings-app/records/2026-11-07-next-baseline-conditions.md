# 下一完整基线恢复：条件调查（仅既有证据）

结论：**NOT_READY_FOR_DEVICE_EXECUTION**。当前无法从保留证据确定真实阵列的完整可读容量，也无法排除 ROM 读取路径的16MiB地址别名。不能选择16MiB或32MiB作为已验证事实。`0x1940c8` 的密度字节在固定 SDK 表中映射为标称32MB；这是已保存 JEDEC 响应的解释，不是独立的物理密度或全32MiB地址证明。

本调查由 `operation-bd22893ddf4e437b832e4631f7592051` 承载，owner `codex-01a153ef`、coordinator generation2，CPU1/RAM256MiB/disk256MiB/w1。仅读取固定文件与静态源码，未 acquire、未打开串口、未执行设备命令/ROM/stub/flash/设置/刷机/网络。没有修改源码、旧记录、账本或tracker。

## 当前事实与假设分离

| 问题 | 已有可核验事实 | 尚不能推出的结论／缺项 |
|---|---|---|
| 退役终态 | 退役记录 SHA `9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728` 为 USER_RETIRED_WITH_UNKNOWN；`restore_ok=false`、final_settings UNKNOWN；旧gen11/operation5de789调度已退役 | 不是设置恢复、健康验收、备份或数据相等成功；旧token/fence不可当新预约复用 |
| 已保存 flash-id | latest53b3/v4 两次identity为 MAC a0:f2:62:e3:0b:68、JEDEC0x1940c8、stubfalse；固定cmds.py以高字节0x19查表为32MB | 尚无本轮已保存 SFDP 或独立精确料号/物理密度依据；SDK映射不证明实际阵列高地址可独立访问 |
| 旧v2在2MiB失败 | 离线解码原TX为32769个0x0e/64B请求；前32768成功，最后地址0x200000收到合法封装的非零status0109；已保存镜像只有2097152B；TX没有0x0b | 错误09的ROM内部原因 UNKNOWN。它不是已经证明的串口超时/丢字节；也不能只凭边界值认定物理容量2MiB |
| RAM几何假设 | v2直接loader.read_flash绕开cmds._set_flash_parameters。v4 两次发送精确32MiB RAM tuple并获得完整合法ACK；0x1fffc0及0x200000各64B短读成功 | 支持“旧RAM几何配置可能有关”的假设；不同运行与不同长度不能单独建立旧故障因果，也不能证明长串行传输可靠性 |
| 高地址请求封装 | v4 原TX保留完整32位地址（含0x1060100/0x1060140/0x1ffffc0），18个64B请求均有成功响应；两个pass各576B且digest相同 | 主机32位字段不等于ROM底层SPI发出了4字节地址；ACK不证明SPI地址模式或ROM实现支持全32MiB |
| 地址别名 | 每个pass的0x60100与0x1060100、0x60140与0x1060140分别字节相同，且两对均非均匀；离线复核样本SHA与原raw一致 | 相同可能来自地址路径别名，也可能是实际重复内容。不能证明别名存在，更不能证明不存在；重复相同短读不增加独立性 |
| 无stub路径限制 | 固定SDK明确提示非受支持stub路径的>16MB“不完全支持”；ESP32S3ROM继承ESP32ROM，其read_flash_slow把32位offset封装给0x0e | 未获得真实S3 ROM读函数内部地址宽度/底层SPI事务的支持依据；host Python不是ROM实现。不能把16MiB警告当实际物理容量结论 |
| SFDP入口 | SDK有read_spiflash_sfdp→0x5a、24位SFDP区域地址、8dummy；CLI每次只允许1–4B。现冻结helper只允许RDID(0x9f,b'',24,None,0,0) | 现有批准helper不能读取SFDP；不能借任意SPI接口绕过guard。SFDP参数区域24位地址与阵列读取地址宽度是不同概念 |

## 精确静态依据

以下完整路径、当前SHA及其与v4 pins匹配结果在 `audit.json.references`；未 import 或执行设备/helper模块。

- 固定SDK `/Users/jiyu/.espressif/python_env/idf6.0_py3.11_env/lib/python3.11/site-packages/esptool/cmds.py:77–85,352–363`：JEDEC lookup；`1808–1818,1850–1860`：读写前RAM参数及非stub>16MB警告；`2086–2103`：SFDP CLI的1–4B上限。
- 同SDK `targets/esp32s3.py:15`：继承关系；`targets/esp32.py:390–415`：ROM0x0e/64B、`struct.pack('<II', offset, length)`；只能证明host envelope。
- 同SDK `loader.py:1827–1856`：SPI_SET_PARAMS对应ROM RAM flashchip结构；`1867–1875,1948–1996`：SPI控制器寄存器操作、只恢复部分寄存器、SFDP0x5a入口。这里没有阵列4字节地址支持证明。
- `/private/tmp/gen11-full-samefd-package-v2-1107/read_core.py:78–103`：旧opcode/地址序列/volatile寄存器白名单及仅RDID限制；`wire_evidence.py:45–53`：READ封装和status校验。
- `/private/tmp/gen11-boundary-v3-package-1107/boundary_core.py:7–8,14–25,33–45`：固定地址及一次RAM tuple；`/private/tmp/gen11-boundary-v4-package-1107/envelope_core.py:9–40`：完整ACK封装验证，未增加SFDP准入。
- v4计划 `/private/tmp/gen11-boundary-v4-package-1107/plan.json:135` 已明确保留“非stub32MiB地址路径支持或独立高地址机制/参考＋多样nonalias witness”前置。本调查不增加一个替代备份的稀疏探针门槛，也不放宽该前置。

## 可审查的条件表

| 条件 | 当前状态 | 可接受补证边界 | 是否需新任务／潜在副作用 |
|---|---|---|---|
| 当前实际设备、身份与占用 | 历史identity存在；当前连接/运行态未观察 | 下一设备任务重新核对硬件ID、owner/fence、候选/hello、占用与清理责任 | 必须新设备准入/预约；C退役不是新动作授权 |
| 可信几何依据 | JEDEC标称32MB；实际density仍UNKNOWN | 若已有准确绑定该器件的SFDP原始字节或精确料号/可信规格，可先独立静态核验；不要求同时集齐所有替代来源 | 本次只能复核已有文件；没有补证时保持UNKNOWN |
| ROM／传输地址路径 | 全32MiB支持和无别名UNKNOWN | 精确S3 ROM实现/适用官方支持依据，或另一个经过审查的独立高地址读取参考；再结合多样的非均匀、不相等高低地址witness。单个不相等只排除该点简单mod16，不能证明所有地址 | 不新增通用协议、工具修复或stub绕过；任何改路径／地址模式／新设备命令都需独立范围准入 |
| 长读取可靠性 | v2完整尝试失败；v4只有稀疏1152B | 已证明支持的地址路径上，完整两份32MiB实际响应、全范围coverage/byte count/raw/status/digest及独立复核 | 新设备任务；不能重复旧盲读，也不能缩为16MiB或填充重复高半区 |
| 备份与独立验证 | full_backup=false/full_verify=false | 原完整32MiB双读、独立review/逐范围验证、可信备份保留、数据条件与回退依据全部满足 | 稀疏样本、同FD相等、JEDEC/SFDP都不能代替备份 |
| 数据／恢复证明 | final_settings UNKNOWN、restorefalse，旧失败不变 | 原NVS/偏好、配对/校准、八Pet规则、正常终态与恢复证明边界仍适用；新正常boot后自主写入须真实记录 | C未豁免UNKNOWN。ROM前采样不能推出boot后最终设置；不得写raw NVS补齐 |
| 预算／停止清理 | 本次只有小报告；旧载荷未删除 | 新任务前重新计入所有旧raw、失败/immutable attempts、两个32MiB镜像、coverage、必要cleanup reserve及metadata，保持原总251/256MiB和已批准类别方案 | 资源不足即前检停止，不能借新operation抹除旧载荷或静默提升上限 |

## 一个有界下一步骤（提案，未授权执行）

在没有现成可信SFDP/料号证据可静态核验的情况下，建议父准备**一次只取几何元数据的设备诊断任务**，用于区分“标称容量”和“实际受管读取路径”。它不是完整基线恢复尝试：

1. 新任务必须先固定设备/owner/新fence、精确SDK/hash、独立审查过的只读入口与其volatile操作清单、raw证据上限和正常退出责任。现v2/v4 helper的RDID guard不允许SFDP，因此当前执行状态是BLOCKED；本调查没有改guard或准备可运行设备命令。若范围决定仍禁止新入口，则只收现成外部料号/已保存SFDP，保持blocked。
2. 可审查的采集边界为SFDP地址0x000000..0x0000ff，最多256B、64个1–4B读取、单次连接，不做flash-array READ、不写地址模式、不stub、不擦写；ROM元数据工作窗口最多60秒，正常退出/hello/串口关闭使用单独预留窗口与原清理合同。无自动重连或重试。256B仅是上限，不保证包含该器件所需表。
3. 必须保存每次真实请求/响应/status、原始SFDP字节、identity、UTC/monotonic、hash及独立解码依据。没有有效SFDP签名、合法参数头／所需表落在窗口外、短读/错status/identity或pin漂移/任何budget/deadline问题立即停止；不得扩大窗口、改命令或回落盲读。不能验证参数语义就继续标UNKNOWN。
4. 即使SFDP报告32MiB，也只补几何元数据；**不得因此启动完整双读或刷写**。全32MiB ROM地址路径仍须上述独立支持证据，不能用SFDP的24位参数地址推导阵列地址宽度。若SDK/ROM限制不能被已有可信支持依据排除，停止并回到明确范围决定；不在这里开发新机制。

“只读”仅指不编程/擦除flash阵列。SDK SFDP入口会写SPI控制器volatile寄存器，并仅恢复部分寄存器；进入ROM/reset会中断正常App，重新boot后正常App可能自主累计Pet或持久化设置。因此未来任务不能声称无运行态／持久化副作用，需要原cleanup/normal-hello/数据保留责任与副作用记录。该提案不授权现在触碰设备。

## 原始证据与检查

- latest53b3报告 `/private/tmp/gen11-boundary-v4-managed-report-1107.json` SHA `b96400b60fcf686ecc0c80854cb53c3ddce0cb789c1a9503b3c68422501ebf6c`。
- v4 RX `/private/tmp/gen11-boundary-v4-output-1107/acquisition-wire-rx.raw` SHA `d87e3aa3ba97a7746bf8fd364273410322f52fc81c30a02be453e58d678c70e9`；TX SHA `3813676a8c0d9ea5c06820568f0ddf2bdda65eb12027de14739a5781145faf54`；两个576B样本同SHA `0f45bd398ec59e475a407af22f1a5ffa72113c3bafe9b897a7db6c1aef5f5c48`。
- v2 `/private/tmp/gen11-full-samefd-v2-output-1107/acquisition-wire-rx.raw` SHA `0770f73f65a2bd20b88b9ae37851f915fcb0e754322d2b9dcb8e4f04123639ef`；TX SHA `417c0b54cc19a39ded4215648bfcdd44bfadc6df5d92537425667820b9481a21`；2MiB前缀 SHA `2552208102b51b35254c1c78b630b114f37776b4da2a3d79a84967eaf0264a54`。
- 实际离线 `audit_saved_evidence.py` raw exit0：流式hash核验全部v2/v4报告所列原产物，独立解码保存SLIP/read/status/地址/geometry tuple并复核样本；固定SDK/helper当前字节匹配原v4 pins。没有导入会连接设备的模块。报告/源证据SHA、原路径和实际0f源码探针见audit.json。

结尾状态仍为UNKNOWN/restorefalse/未建立可信完整备份；没有新的设备attempt。下一步只是一份可审提案，当前operation结束后由父释放资源。
