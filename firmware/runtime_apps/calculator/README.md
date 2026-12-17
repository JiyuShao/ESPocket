# Calculator 本地 Runtime App

应用身份为 `espocket.app.calculator`，版本 `0.1.0`，支持 `espocket`。圆屏界面、业务 JavaScript 和导航声明都位于本 App 的 `src/`，平台不替换界面文档。

## 构建与发行限制

本目录仅保留本地开发源码，不进入默认 LittleFS 镜像。由于缺少可核验的再发行授权，`npm run build` 调用的打包工具会拒绝生成 BPK；不得通过修改 manifest 声明绕过。取得授权后仍需满足[发行输入要求](../../../docs/development/runtime-release.md)。

## 维护

- 修改 `src/res/root.json` 中的圆屏布局；不要在 System 中按 App ID 覆盖资源。
- 修改 `src/app/` 中的业务代码；导航状态由 ESPocket 的单一 App Page 栈管理。
- 用户配置放在 AppData，音频资源放在 AppFiles；更新时保留用户数据。
- 来源版本和原包摘要见 `upstream.json`。原包未附带许可证，本次为本地适配，尚未核实再发行条款，不上传 Catalog。

迁移状态、设备替换和证据由 [020](https://github.com/JiyuShao/ESPocket/issues?q=is%3Aissue%20%22.scratch%2F020-local-runtime-apps%2F%22) 持有。
