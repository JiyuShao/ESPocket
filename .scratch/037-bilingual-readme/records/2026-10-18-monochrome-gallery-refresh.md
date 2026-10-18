# 黑白系统样式 README 图集刷新

日期：2026-10-18。用户引用“确认 runtime 布局修改方式”会话，要求按新样式重新生成。

## 交付与来源

重新读取会话 `01a114fb-f84e-7ae0-88a7-c2f345cd9ef8` 后，使用其已有真实设备帧更新双语 README。当前图集为 35 张：19 张替换、6 张新增、10 张较早陪伴样例保留。撤下 12 张旧配色设置详情与系统 Overlay，原始设备截图仍位于相应 build artifact。没有为生成 README 连接串口或操作设备。

- 22 张图来自已部署 `77f910e7c`：Launcher 三页、新 Native 图标、Quick Settings、选择页、五张全尺寸表盘、八项 App 和 Settings 首页。逐项校验 `acceptance-v15.json` 引用的五套报告身份、PASS 与 SHA-256，未混入失败的中间表盘截图。
- 3 张图来自同系列早期黑白样式 `61831bd6f`：App Store、Native Hello、Runtime Hello。Store 采用 `store-ready` 的实际加载完成帧；早期 App 脚本整体 FAIL，Hello 两项各自 PASS。此处不将 Store 截图解释为启动时延或最新候选复验通过。
- 10 张陪伴交互与八角色样例沿用 `80bafd5cd`，README 明确注明较早版本。对应 actions 与 rotation 报告均 PASS；本轮不重做该设备验收。

Launcher 操作说明同步改为三列两行、底部分页点击与横向翻页；控制中心同步描述 Wi-Fi、静音、亮度滑杆与 Settings 入口。Chronos 目录、四张表盘分享页及第三方权利说明保留。并行 NES App 的集成尚在进行；不为其伪造游戏运行截图。

## 图片处理

所有图片保留原始 466×466 尺寸和屏幕可见像素，只给圆屏以外区域添加 alpha。Settings 首页私人 SSID 区域 `(282,228)-(355,257)` 使用同一原卡片底色遮盖，没有替换文字或重绘控件。App Store 的矩形内容按真实圆屏边界裁切，不把屏幕外内容伪装成可见界面。

| 图片 | 镜像 identity | 原始设备帧 | 原始 SHA-256 |
| --- | --- | --- | --- |
| `companion-home.png` | `77f910e7c` | `build/monochrome-system-20261018/full-1451374c-ad24-49f8-8aa1-9c546585b62d/full-face-5.png` | `fb6c6385a1521e0d02ac34574c5698883fbe4a97b07a10c88ccfc730cb8b5375` |
| `watch-face-selector.png` | `77f910e7c` | `build/monochrome-system-20261018/switching-c5c8ca3e-8c15-472a-9ae5-6124854d1edf/selector-initial.png` | `c3f187d7334f35f7527e1444d1178c6a7768cc0a2873a1bcf49b007a2bd3a12a` |
| `quick-settings.png` | `77f910e7c` | `build/monochrome-system-20261018/quick-settings-4a74b9e3-60f4-49b0-a086-6545dfc61b9f/brightness-restored.png` | `23659cdb256411ab7921f36f1999803ca51a56cf0a9aadc1a81079d3e19fccca` |
| `launcher.png` | `77f910e7c` | `build/monochrome-system-20261018/launcher-7adb65c0-1eab-47dc-acce-920aff8db04b/group-1.png` | `c211a57b2e826a3d47e8f65861285220de6a0af3f0c1c8f7cdc1dfb1450fd5fc` |
| `launcher-games.png` | `77f910e7c` | `build/monochrome-system-20261018/launcher-7adb65c0-1eab-47dc-acce-920aff8db04b/group-2.png` | `58ace17552fad778897a6beb5cee51b798131ec61d1b3596353ac9923020690e` |
| `launcher-more.png` | `77f910e7c` | `build/monochrome-system-20261018/launcher-7adb65c0-1eab-47dc-acce-920aff8db04b/group-3.png` | `fa59828e10376ccdc43c84b2cd8f9d1a3d8765a3eabd98d5476fcb2b18b4c4bb` |
| `watch-face-tiger.png` | `77f910e7c` | `build/monochrome-system-20261018/full-1451374c-ad24-49f8-8aa1-9c546585b62d/full-face-1.png` | `e9cfc37fc2b36a312bd665251be1aeb9cd5763a70c04df87b3374908c3f28222` |
| `watch-face-blue-arctic.png` | `77f910e7c` | `build/monochrome-system-20261018/full-1451374c-ad24-49f8-8aa1-9c546585b62d/full-face-2.png` | `abe5012916f6ce32f69abf6e332efea81993b330c97f03340d951ab6c5d50491` |
| `watch-face-clean-outline.png` | `77f910e7c` | `build/monochrome-system-20261018/full-1451374c-ad24-49f8-8aa1-9c546585b62d/full-face-3.png` | `362f49f717c4c46597979e169b85190829f7be279d5ac37a9fe0d972e3c53da1` |
| `watch-face-batslap.png` | `77f910e7c` | `build/monochrome-system-20261018/full-1451374c-ad24-49f8-8aa1-9c546585b62d/full-face-4.png` | `e676ecff6b293f4fc641d31217bb889f050efc4c8302f926e35df3d892b6d047` |
| `companion-pet.png` | `80bafd5cd` | `build/unified-watchface-20261018/actions-1597729f-2711-4c64-ae7f-78b30303dc33/pet-response.png` | `938353113f610cc1403a1c008d35b95f60ae116d9bf8adb04d62495e5eb5868d` |
| `companion-feed.png` | `80bafd5cd` | `build/unified-watchface-20261018/actions-1597729f-2711-4c64-ae7f-78b30303dc33/feed-response.png` | `a6c6a7977e81b2949b00ccd144527cb8b13ac861d82e789eb4b30c3455acca2d` |
| `settings.png` | `77f910e7c` | `build/monochrome-system-20261018/quick-settings-4a74b9e3-60f4-49b0-a086-6545dfc61b9f/settings-root.png` | `3336e18a368c43bc8d51691f9e2117e61dadcf9573b6fe1f8ec3e9361592b36a` |
| `brick-breaker.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/brick_breaker.png` | `2808992900b83b249558d65c193b44278d6ecfc8111affd77a5597bfb82cce16` |
| `bubble-wrap.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/bubble_wrap.png` | `1f72a371e2646ef93e7614b3cc03c04451a1e43603bc837cc1d157eb2d353594` |
| `pinball.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/pinball.png` | `44d9c1e4098ca6204692b36cfc2cf35a2a5f64c4f52883cc89bc5d334db4f325` |
| `gravity-maze.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/gravity_maze.png` | `b07687ca3e781c7781001da32b00c698e86e8cd6a8d06911dba5e375429701f1` |
| `water.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/water.png` | `92e9af3da9123b9229ecc7ed609f220805b0540a2ed4724b6358a400a9794115` |
| `solar-system-menu.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/solar_system.png` | `daba2881adca23c036fbb78b5cc20734ce49e994a0aa3691330663261dfc0ede` |
| `calculator.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/calculator.png` | `a8e1c8d4bc53ac8412637f78d1c82ed9d263c9ae919e472972f75b3edbf54442` |
| `ble-remote.png` | `77f910e7c` | `build/monochrome-system-20261018/native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/ble_remote.png` | `f1879236699ef4b8078d2a9e05e9d612bc0338f8a410235af5ee532a2061d0b7` |
| `companion-eevee.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-0.png` | `eb63d7369b72761ee47f4c4800049707ea2f5e29d326f7fd4181941e521561d3` |
| `companion-snorlax.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-1.png` | `1773a0658408ae129e0948408aaa9365a381c8add7f7251402f533dc4433de64` |
| `companion-bulbasaur.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-2.png` | `aecce3a1a1b2c86b4bb10bd6c914be30adf44a6f49621c553f427b09f27426b0` |
| `companion-charmander.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-3.png` | `e6f9b9903d42745351a60f59d87b23f98986fdbc5f3c6af90c1e661e24bf7b29` |
| `companion-squirtle.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-4.png` | `84afa25abc9d42a4e1d687225b0bb73cba6f032e32a591f26305f6e7732aec25` |
| `companion-pikachu.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-5.png` | `c6db0d9f48fede653fc66a65531c9f460d887ba7485e4039e28b0118171ad259` |
| `companion-psyduck.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-6.png` | `681cf8c154a7171cead8a4b4f5ba5543d58f668c5618a26448586e7a100fa072` |
| `companion-gengar.png` | `80bafd5cd` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-7.png` | `d5567ab2434d72f60f134149cdf328833c844ca9603ef9a835266a34973f7034` |
| `quick-settings-muted.png` | `77f910e7c` | `build/monochrome-system-20261018/quick-settings-4a74b9e3-60f4-49b0-a086-6545dfc61b9f/mute-on.png` | `b9375ead96bd00615a66302c608efbc818f3d195195c404082631b041252678d` |
| `quick-settings-brightness.png` | `77f910e7c` | `build/monochrome-system-20261018/quick-settings-4a74b9e3-60f4-49b0-a086-6545dfc61b9f/brightness-high.png` | `f8e179c3ba47b7dea4b2f9fa147c14196a8564a54f83612b2b54cc07557ca675` |
| `quick-settings-wifi-off.png` | `77f910e7c` | `build/monochrome-system-20261018/quick-settings-4a74b9e3-60f4-49b0-a086-6545dfc61b9f/wifi-off.png` | `4463ee340b12a21cda5bd47f1a0610207f136712d09a26f29797f7a2a4ce1901` |
| `app-store.png` | `61831bd6f` | `build/monochrome-system-20261018/store-ready-6aeb0340-3811-416f-9ff4-4b81a111b4c6/store.png` | `a3635fe8c9316666f1355274d9a2280d98e2ca8032d61173c15bf42cd93eaa35` |
| `hello-native.png` | `61831bd6f` | `build/monochrome-system-20261018/native-apps-400e0442-da66-48a4-a44e-d9a6b6f5190d/hello.png` | `060ad0c44e28a2dcab6698aeb3a4aeb3e0e37ed94664c49f97db55784d8144c5` |
| `hello-runtime.png` | `61831bd6f` | `build/monochrome-system-20261018/native-apps-400e0442-da66-48a4-a44e-d9a6b6f5190d/hello_runtime.png` | `8cd501ab3a53149daa906430214e8400f4365bad36c30194a79e8123b5c2ab45` |

## 检查与剩余边界

- 两份 README 图片序列与原始图片链接一致，共 35 张，四个 Chronos 分享链接与构建命令一致。
- 与原始 RGB 逐像素比对，仅允许已记录的 SSID 区域变化；检查圆屏中心不透明、角落透明。
- 本地 Markdown 渲染加 Playwright/Chrome 检查英文／中文的 1100px 桌面与 390px 手机宽度，35 张图片均加载，手机无横向溢出，并检查八角色展开区域。此结果不等于 GitHub 服务端渲染测试。
- `python3 scripts/docs/check.py --markdown` 与 `git diff --check` 通过。
- 未修改 firmware，不重跑或冒充设备验收。设备渲染帧不证明实体触摸、GPIO、FPS、功耗、声学或完整应用验收。
- AI Chatbot、左右 Card、星球浏览及新版设置详情／系统 Overlay 仍待补图，由 [02](../issues/02-remaining-captures.md) 持有；本轮 [03](../issues/03-monochrome-gallery-refresh.md) 负责的样式刷新完成。

本地生成脚本、来源清单及可视预览位于 `build/readme-refresh-20261018/`；公开图片位于 `docs/assets/readme/`。
