# 2026-11-03 — Calculator 与 Weather 的 Launcher 图标补充

## 用户要求与边界

用户补充：“calculator 和 weather 在 Launcher 里的 logo 与其他的不一致，可以重新生成类似的 logo”。这是对当前原生迁移工作的图标补充，允许重绘两个 Launcher 入口图标；Weather 页面内部的原天气图标继续按此前决定复用，不与入口图标混淆。Calculator 只调整入口美术与必要包资源，不改执行模型或计算功能。

## 已核实风格与设计产物

现有生成器采用项目自有几何 SVG：64×64 画布、白色 3.5px 圆端圆角线条、透明底，输出 64×64 PNG；Launcher 的深色承托底提供两主题对比。现有 Calculator 源 imageSet 声明 92×92，未纳入该统一几何图标生成链。未核实当前设备实际资源，不凭源声明断言设备正在显示哪一版本。

本轮已生成两枚设计资源并实际查看并排预览：Calculator 为屏幕与按键组成的计算器轮廓，Weather 为太阳与云；前面三个对照为现有 Native、Store、BLE Remote 图标。生成使用 sharp，未调用图像生成 API；尚未写入产品 App 资源、生成器或安装包，也未部署。

本机预览与 SVG／PNG 输出位于本聊天 visualizations 的 launcher-icons 目录。为避免只依赖临时路径，下面保存完整 SVG 源设计与输出摘要；执行票应将确认设计接入既有可重现生成链、提交正式源资源及产物。

## Calculator 源设计

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><g fill="none" stroke="#fff" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><rect x="15" y="7" width="34" height="50" rx="6"/><rect x="21" y="14" width="22" height="11" rx="2"/><path d="M22 34h3m-3 8h3m-3 8h3m7-16h3m-3 8h3m-3 8h3M43 34v16"/></g></svg>
```

- SVG SHA-256：`805780ecc602ec292e84855cf8c29103eda664a97a4171d573005621e78f95d0`。
- PNG SHA-256：`eb65d2acc8f73ccb0d3bebfeac422b98259f8eceed6560f2a0a20a803b03b8a6`。
## Weather 源设计

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><g fill="none" stroke="#fff" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><path d="M15 27a10 10 0 1 1 17-8M22 5v4M8 11l3 3M4 25h4M35 9l-3 3M19 49h28a10 10 0 0 0 1-20 14 14 0 0 0-27-1 11 11 0 0 0-2 21Z"/></g></svg>
```

- SVG SHA-256：`2abc71d5234165b51aa4412ec298dd5b7ee4eea373360c7b1d69040ea28cbe93`。
- PNG SHA-256：`3181920379caca1334876e6a3b392baa0dc4cb48daa8c25b3c32b137b15b09b9`。

## 接续执行

08 独立完成 Calculator 入口；09 依赖 Native Weather 首页的真实应用资源承载后接入 Weather 入口。两票均以 App 自有图标声明进入 Core／Launcher 现有加载链，不增加 Shell 的 App 身份特判。07 完整候选验收增加两枚图标的明暗主题及实际启动核对。当前没有任何领取／构建／真机完成结论。

## 持久执行指令

```agent-control
{"schema_version":1,"id":"native-weather-launcher-icons-20261103-01","action":"execute","host_id":"local","target_thread_id":"01a153ef-5bce-7053-bb82-44315bc10c87","authorization":"用户追加要求 Calculator 和 Weather 的 Launcher logo 与现有其他图标一致，允许重新生成。本轮已生成可复现SVG设计，08替换Calculator入口，09依赖03接入Native Weather入口；保持Weather内容图标及Calculator业务不变，07在组合候选核对两图标，不自行卸载旧包或删除用户数据。","tickets":[".scratch/041-native-weather/issues/08-calculator-launcher-icon.md",".scratch/041-native-weather/issues/09-weather-launcher-icon.md"]}
```
