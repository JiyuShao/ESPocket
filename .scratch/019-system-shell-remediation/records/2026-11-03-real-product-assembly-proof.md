# 2026-11-03 — 真实 Product 装配失败 Host 交付

[019/01](../issues/01-close-initialization-cleanup-gaps.md) 的完整 Product 装配离线缺口已有测试交付，尚未独立接受或关闭整票。固定源码 `59446a20269517da5c6304cc1a6fb9906b8e5371`、tree `360c3c50ca80edc60e0badad3fb62e79e0a7434e`，基线 c76f7c5；27个文件全部位于 `test_real_product_assembly_failure.py` 及其 `fixtures/real_product_assembly_failure` 两范围。原22个非 runner／CMake 文件 mode/blob 与 a896 检查点相同，生产源码、补丁、配置未修改。

测试编译真实完整 Product／Core／Runtime／GUI／Display／Storage／Shell／Native App 翻译单元，硬件、字体与 Host RTOS 适配明确为受控边界。最终 clean literal unittest 发现并执行2项测试，完整构建及 normal、fonts_before、fonts_after、shell_lock、display_unavailable 五控制均通过；12条真实子命令全部退出0且wait。失败当点验证 Shell Owner 失效、callback Owner 空、连接断开、Core Scheduler 失效、Product binding 无效及 DisplaySource 停止。真实 Signal 的 disconnected slot 可以保留 gesture backing，直至实际 Display deinit 后验证其释放；原过早断言的失败保留，timer终结仅由真实Scheduler销毁间接支持。

原 a896 的最终定向测试因3GiB守卫退出-9，未追认通过。后继真实构建发现 Ninja 默认给 compiler 单独建组；console任务池修复经过真实默认池 orphan red／console green、内部子树停止及实际Product外组SIGKILL验证。95981故意中断的原始-9和不完整inner记录保留。最终driver记录915个compile/link edges、3个try_compile graph及可达任务分类；两个apidoc custom未被本目标使用，不声称所有target均已证明。资源／原生产纹理生成器的argv、PID／PGID、wait及原产物字节一致有独立receipt。正常定向测试不创建脱组实验，外组破坏性对照仅走显式diagnostic入口；单PID强杀和主动setsid逃逸不在证明范围。

最终测试峰值采样RSS633152KiB、总盘2970288KiB，1CPU／768MiB／4GiB守卫未触发。父核验92份产物引用、27源文件、冻结输入、3279已记录PID及24组，当前无已知／相关进程与打开文件；原incident02缺少历史身份的限制保留。报告 `/private/tmp/espocket-product-c76-full-source-evidence-20261103/delivery-report.json` SHA256 `9f406030e50d85b549278da2c88b2a46822849fcddc4d55ac1b2d24ad71570fb`，metadata SHA256 `179043f3981b208b550bb5aaefe0309ab8154a9f18d3f1a0c9df2655ccb18df9`，父核验证据 `/private/tmp/espocket-product-594-parent-collected-20261103.json`。既有后端登记 delivery-5696af0fa95a43a1943dab786855b277，原生completed／idle后合法delivered释放作者claim。

Host实际安装12个Native实例；三个builtin Runtime包因真实非ESP package_sha256返回package_digest_unavailable未安装／执行，Runtime Owner存在不等于Runtime业务通过。独立审查、完整SOURCE、串行组合本身检查、production／manifest、设备诊断、物理输入／显示／显式重启及整票验收仍分别保留。收费云CI保持user_disabled、ci_passed=false，旧UNKNOWN／设备备份与缺失observer决定不变。Shell c76的独立正式通过与2f0baf8新组合在途事实沿[统一接续记录](../../039-parallel-delivery/records/2026-11-03-controlled-release-and-shell-cleanup.md)。

独立审查后继已完成：真实native01a19931 completed／idle，Standards0／Spec0；fresh literal两测试／0skip／490.257s、五模式和12内部命令均0。报告 `/private/tmp/espocket-product-594-independent-review-evidence-20261103/report.json` SHA256 `2a5928f345c71430a57e55ce5a360d09a16099928da1d202cc9a38b525fe0bc9`、86项索引SHA256 `3754039e4ea5af10233ffa5f2730c3558b061e0f9ed85c8726a017284aebf6db` 由父重新回读；27源码、固定594／tree360c／clean及1961个已观察PID/start／12组当前无live均核对后，原review领取合法delivered释放。父证据 `/private/tmp/espocket-product-594-review-parent-artifacts-20261103.json` 和同前缀 `-OS-20261103.json`。

编译覆盖按实际执行纠正：891个compile_commands声明、915条配置编译／链接边，目标实际构建858对象／881actions；未执行33声明归属不可达的可选mbedx50912／mbedtls21，不缺本次完整Product／Core／Runtime／GUI／Display／Storage／Shell／Native必需链。前文口头“891个编译单元”只可指配置声明，不能当作全部执行。源码未因此更改。

独立准备首attempt外部du监控因临时目录rename raw1，未取得child wait，旧child exit仍UNKNOWN；原执行当前已无匹配，新的prepare02独立wait0。Ninja显式诊断01在复现默认池orphan后killpg EPERM，保留raw1／incomplete；后续按精确身份核对无live且未发signal。新路径diagnostic02实际raw0，旧配置orphan红、console清理绿和三个internal stop控制完成。没有把重复killpg假设记为已确诊源bug。采样CPU峰131%不表示CPU affinity硬限制，编译-j1；RSS峰638512KiB、总盘1771636KiB，无guard触发。

同一已绑定独立checker已接续正式SOURCE五命令：全新SDKprepare、literalProduct、完整scripts/check.py、完整后端和diff，尚待真实终态；未提前接受或集成。后续仍须串行组合自身完整检查、适用新production／manifest、实际PR和真机／物理验收。

正式SOURCE实际check-a5e1138723d6421dbdb9f9ffb048d636／原session46001已启动，wrapper `/private/tmp/espocket-product-594-formal-source-wrapper-20261103/`。默认CHECK_RESOURCES的512MiB／1024MiB是现有准入估算，低于独立定向实测638512KiB／1771636KiB；实际监控沿768MiB／4GiB任务上限并说明后加监控与归属覆盖限制。项目总4096MiB／10240MiB、三个worker槽和主机余量另行核对，不把估算当OS隔离，也不另建账本或下调测试门槛。原Shell组合仍健康执行，设备等待仅影响设备范围。

正式SOURCE后继实际失败：check-a5e1138723d6421dbdb9f9ffb048d636的前两命令prepare／literal均0，command3完整统一检查在Runtime update阶段触发4GiB磁盘guard，原始-15／interrupted=true／cleanup_unknown=true；外层session46001 raw1，后两命令未执行，未接受Product交付。guard03 canonical峰4195992KiB、RSS571456KiB，外围全程RSS峰649680KiB；旧alias误计历史与本次真实触发分开。观察到本次自有Runtime独立PGID18347，执行者核对leader启动时间与精确build argv后先冻结再单次清理，当前remaining_live_owned为空；不可wait的孤儿原退出仍null，旧失败／UNKNOWN不可变记录不改。operation-a2c159仍UNKNOWN占用，父须收取原生终态、逐引用和独立OS闭包后，才经既有finish-operation仅释放资源。当前只诊断路径去重和真实总容量，未提高guard或重试；production0e31仍独立在原session78485继续。后继必须基于诊断后的实际资源输入和同一全局预算，不能无变化重跑或以局部绿灯代替正式SOURCE。

资源修复后继已实际启动新SOURCE check-9c10add1424a409792d330f0d25e1091／session54818，原失败不改。production结束并释放后，在同一10GiB全局预算内序列准入8GiB disk／768MiB RSS、短独占TMPDIR；五命令、源码594／tree360c、SDK／编译器／-j1和断言不变。父核验旧97refs、3源码和8092PID-start／220组superset无当前执行后仅释放旧operation资源，不把旧cleanup_unknown改通过。实际资源依据、PR12已发布范围与新检查证据见[同日接续](../../039-parallel-delivery/records/2026-11-03-controlled-release-and-shell-cleanup.md)。


SOURCE9c10新终态：同一594／tree360c的五命令链仅完成前三条，raw `[0,0,0,-15]`，第5条未执行。完整 `scripts/check.py` 命令确实通过：851发现／850执行／1既有System skip，含Host308／0skip／2431.583s、Agent366／0skip、Shell46／0skip；literal Product另2／0skip／474.338s。整套SOURCE仍failed，不能接受或集成Product。后端cleanup_unknown=false，原operation-cda928已自动released；父重新核验182个唯一文件引用、3份clean594源码与8459PID-start／190组的当前无存活状态，父证明 `/private/tmp/espocket-source9c10-parent-verified-20261103.json`。报告SHA256 `976c3507e638165e8fe322e5b53acd89b95017e3b8968a96f49c9094f156da5a`，不可变check SHA256 `378752a0be7545908b5de85779e8ae0b71f27520bba00880df4e714f460a9544`。

实际失败是独立backend命令期间，资源observer连续10次全树du均遇不同已删除tmp子目录，12.023s后报Disk scan did not stabilize并按规则SIGTERM；52次原始du错误均为owned root后代ENOENT，无EACCES／EPERM／EIO。峰值703856KiB／7151192KiB、无越界；同步磁盘扫描导致已记disk样本最大间隔17.328s，原150ms／2s只是目标节奏，实际RSS最大gap未记录。旧错误及原始工具exit2／wrapper-backend raw1保持；未将后端94个进度点当作完整通过。监控边界修复已沿同一后端reserve operation173146，唯一tmp目录实现有界scandir／lstat、磁盘与RSS解耦、错误及过期failclosed，768MiB／8192MiB限额保持；小型验证、独立review后才安排改变后新attempt。原Device UNKNOWN、单missing待决定、production2f0通过与PR12已发布均保持；没有重跑收费CI。
