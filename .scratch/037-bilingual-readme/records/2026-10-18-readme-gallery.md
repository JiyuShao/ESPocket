# 双语 README 与分类图集整理

日期：2026-10-18。

## 范围与结果

英文 README 为主入口，中文 README 使用相同图像顺序与命令。分类图集使用 41 张设备渲染截图，总计约 695 KiB，覆盖 Home Space、四张 Chronos 静态表盘、八种 Pokémon 角色及交互、九张设置页、四款游戏、工具和系统 Overlay。八角色与额外设置折叠展示。

图片保持 466×466，只将圆屏以外区域设为透明；Settings 首页的私人 Wi-Fi SSID 矩形区域 `(267,199)-(351,226)` 使用原卡片底色遮盖，其余可见像素未修改。不以设备渲染截图证明物理面板、触摸、GPIO 或完整功能验收。

四张静态表盘逐一链接输入清单中的 Chronos 原分享页。Chronos 作为来源目录，不推定其持有每张作品的授权。第三方软件、字体、外部 App 与 Pokémon 素材仍遵守各自说明。

## 截图来源

下表原始文件位于未版本化的本地 build artifact；公开图片保存在 `docs/assets/readme/`。保留原始文件 SHA-256 供比对。设备镜像验收身份由对应来源测试的记录持有，本轮没有重新验收 firmware。

| 发布图片 | 原始设备帧 | 原始 SHA-256 |
| --- | --- | --- |
| `companion-home.png` | `build/unified-watchface-20261018/full-c90b6733-6271-4f08-a2d5-0192f5a7e1eb/full-face-1.png` | `720e200c1e3ea03bd367bc1c44f610500efcb07c3c778664ac5f3169059d17ad` |
| `watch-face-selector.png` | `build/unified-watchface-20261018/actions-1597729f-2711-4c64-ae7f-78b30303dc33/selector-after-hold.png` | `162b3df37570dcbf98c1a2263940f96535ba168c75acbda9c984cb1297febe56` |
| `quick-settings.png` | `build/product-settings-device-20261018/calibration-v7/top-QS.png` | `2f00a8ff41e1975de8a2c0e970510f784f4598dba678890e06c3f7cd968ae7a9` |
| `launcher.png` | `build/product-settings-device-20261018/launcher-77e9eafc-4194-4db2-b51e-40a3f1ee96a8/group-1.png` | `12fed779dc9b9a42cf03e87b371494e348646233d92a50dde88fcaa33957c699` |
| `launcher-games.png` | `build/product-settings-device-20261018/launcher-77e9eafc-4194-4db2-b51e-40a3f1ee96a8/group-2.png` | `fbc970dc91144da1c84d276a8c0d821c782cb59271cd48326f3e23be0f9ac358` |
| `launcher-more.png` | `build/product-settings-device-20261018/launcher-77e9eafc-4194-4db2-b51e-40a3f1ee96a8/group-3.png` | `e8a51db1e50ad4917316727c7a7d940662084151083a42dcec29cd8ded8336a5` |
| `watch-face-tiger.png` | `build/unified-watchface-20261018/full-c90b6733-6271-4f08-a2d5-0192f5a7e1eb/full-face-2.png` | `5dae15d594fee299da43e9ec459354c10029915f8eb9266355034fe2ab179155` |
| `watch-face-blue-arctic.png` | `build/unified-watchface-20261018/full-c90b6733-6271-4f08-a2d5-0192f5a7e1eb/full-face-3.png` | `bc72a0135a23900ba709a40c0a1d4096021ca67be0733dd70a517887b389acd9` |
| `watch-face-clean-outline.png` | `build/unified-watchface-20261018/full-c90b6733-6271-4f08-a2d5-0192f5a7e1eb/full-face-4.png` | `2f0cd4d0f5014be3773c2ad4dedebca335c621397ea317269bfec9808a40481a` |
| `watch-face-batslap.png` | `build/unified-watchface-20261018/full-c90b6733-6271-4f08-a2d5-0192f5a7e1eb/full-face-5.png` | `c17c00aade56d8b913ac27eafce5fa46bd955e91797a3c1acc9c8cb7562f4033` |
| `companion-pet.png` | `build/unified-watchface-20261018/actions-1597729f-2711-4c64-ae7f-78b30303dc33/pet-response.png` | `938353113f610cc1403a1c008d35b95f60ae116d9bf8adb04d62495e5eb5868d` |
| `companion-feed.png` | `build/unified-watchface-20261018/actions-1597729f-2711-4c64-ae7f-78b30303dc33/feed-response.png` | `a6c6a7977e81b2949b00ccd144527cb8b13ac861d82e789eb4b30c3455acca2d` |
| `settings.png` | `build/product-settings-device-20261018/settings-initial/settings-root.png` | `b0c6a2a162f7348b85343730103eb5b809906f8fcbac79be96cefd4d77d43b21` |
| `settings-sound.png` | `build/product-settings-device-20261018/settings-sound-display/sound-muted.png` | `d0083cf00218d10c1d7909386b9daae17e04d2eb6f9a8071a459f6a72eb3302d` |
| `settings-theme.png` | `build/product-settings-device-20261018/timeout-v8-before-apps/display-header.png` | `570fe0c3c3417d0adce6797909f478bc24d5c1ba0f2e76c914aafef7c4bc865a` |
| `settings-display.png` | `build/product-settings-device-20261018/timeout-v8-before-apps/restore-timeout-30.png` | `e697a5eb727ced830f0889e67f104d4c0f043890821dbf2b91b571f43bc7a8cf` |
| `settings-power.png` | `build/product-settings-device-20261018/power-v7-inspect/power-top.png` | `49322c09db12485d07b26e46c00767544295c1a0bc08997fb38cdb5613c872a7` |
| `settings-bluetooth.png` | `build/product-settings-device-20261018/ble-v7-corrected/BLE-initialization-stable.png` | `2be93d69a1b86255d769e061e6a578f6c7fa78408e123297093209c6710b1c65` |
| `settings-ble-devices.png` | `build/product-settings-device-20261018/ble-v7-corrected/BLE-bottom.png` | `1f5297debd1846481c95150c52ac58b9b87d7c510f6610511968abe988536912` |
| `settings-more.png` | `build/product-settings-device-20261018/settings-r3-calibrate/more-top-r3.png` | `5c4c07209d0d826ea28b00fd024d21faf511998f563efc0bf4f8316581e2d493` |
| `settings-about.png` | `build/product-settings-device-20261018/settings-more-preflight/about-r3.png` | `238ee00a846c30b08a663f3e34dc32432fba809dc6a267a39e84991600528dd9` |
| `brick-breaker.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/brick_breaker.png` | `829140209c3935053fd673beb8fa9a3d30adeb093a18d323ddaba9b4b85c4df0` |
| `bubble-wrap.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/bubble_wrap.png` | `8302557c678549104e2f67c432fa208b74951edc4f4f35e557a9137a3d1cf7fe` |
| `pinball.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/pinball.png` | `cc060516caca332cac824e826d199a71523c5a4ac8e87d988a4834a56ff5ab56` |
| `gravity-maze.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/gravity_maze.png` | `0998eb28d9dd8045f670fc8f823fedeb31efa73c6c1c4799e7d39a84d6b3d114` |
| `water.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/water.png` | `dde6e7fed10fa703a63e966760280fb6f8cb700a29a5b605e9a58c89acd8c835` |
| `solar-system-menu.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/solar_system.png` | `daba2881adca23c036fbb78b5cc20734ce49e994a0aa3691330663261dfc0ede` |
| `calculator.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/calculator.png` | `118d870b7cea6f84162e9ecd250910d72f68d8b21ceea20086d9c329bd2563a8` |
| `ble-remote.png` | `build/product-settings-device-20261018/native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/ble_remote.png` | `f1879236699ef4b8078d2a9e05e9d612bc0338f8a410235af5ee532a2061d0b7` |
| `system-keyboard.png` | `build/feedback-device-20261018/probe-test-611a93d9-7fd2-4b60-97af-2a6ba47c58e5/keyboard.png` | `ca38b088329c468923e45f2adcc6e64408d0c39afeaa78c18c3a5b5a014c091f` |
| `system-dialog.png` | `build/feedback-device-20261018/probe-test-611a93d9-7fd2-4b60-97af-2a6ba47c58e5/dialog-two-buttons.png` | `424f17ef499ee90d969e6dc39d517b702e0a92fe62aaa61f7e110cc9618cfc38` |
| `system-dialog-three.png` | `build/feedback-device-20261018/probe-test-611a93d9-7fd2-4b60-97af-2a6ba47c58e5/dialog-three-buttons.png` | `fb77eeb78f0ae9b25edf2dc6a0a4d22bc4e7e64669ccab621e9bdff4bed7149d` |
| `system-loading.png` | `build/feedback-device-20261018/probe-test-611a93d9-7fd2-4b60-97af-2a6ba47c58e5/loading-bottom.png` | `fa09a17be9c52ad05538fb827a1ceaf3b389cf2f66c7a562bba86cecc73d0c66` |
| `companion-eevee.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-0.png` | `eb63d7369b72761ee47f4c4800049707ea2f5e29d326f7fd4181941e521561d3` |
| `companion-snorlax.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-1.png` | `1773a0658408ae129e0948408aaa9365a381c8add7f7251402f533dc4433de64` |
| `companion-bulbasaur.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-2.png` | `aecce3a1a1b2c86b4bb10bd6c914be30adf44a6f49621c553f427b09f27426b0` |
| `companion-charmander.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-3.png` | `e6f9b9903d42745351a60f59d87b23f98986fdbc5f3c6af90c1e661e24bf7b29` |
| `companion-squirtle.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-4.png` | `84afa25abc9d42a4e1d687225b0bb73cba6f032e32a591f26305f6e7732aec25` |
| `companion-pikachu.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-5.png` | `c6db0d9f48fede653fc66a65531c9f460d887ba7485e4039e28b0118171ad259` |
| `companion-psyduck.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-6.png` | `681cf8c154a7171cead8a4b4f5ba5543d58f668c5618a26448586e7a100fa072` |
| `companion-gengar.png` | `build/unified-watchface-20261018/rotation-cb34ddc5-3c8f-468d-93a8-7b3204b23b9b/role-7.png` | `d5567ab2434d72f60f134149cdf328833c844ca9603ef9a835266a34973f7034` |

## 检查与边界

- `python3 scripts/docs/check.py --markdown` 通过；最终检查数量随其他活动会话的文档增量变化。
- 双语图像序列、四个 Chronos 分享页、构建命令及图像尺寸另行逐项比对。
- 用本地 Markdown 渲染加 Playwright/Chrome 检查 1100px 桌面与 390px 手机宽度；所有 41 张图成功加载。原始截图、HTML 预览和排版检查输出保存在本地 `build/readme-gallery-20261018/`，不当作 GitHub 服务端渲染结果。
- 界面混用中英文是原始应用现状。星球画面仅为选择菜单；系统 Overlay 由 Hello Reference App 触发。
- 引用会话“确认 runtime 布局修改方式”（`01a114fb-f84e-7ae0-88a7-c2f345cd9ef8`）持续执行设备回归，本轮未连接或抢占其串口。
- App Store、AI Chatbot、左右 Card、星球浏览及两个 Hello 根页补拍由 [02](../issues/02-remaining-captures.md) 持有。AI Chatbot 会在进入 Chat 页且联网就绪后自动启动 Agent；在当前静音验收约束下未擅自启动。
