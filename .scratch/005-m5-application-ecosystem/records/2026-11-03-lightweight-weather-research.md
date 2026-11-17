# 2026-11-03 — 轻量黑白 Weather 方案核查

用户询问网上是否有更轻量、与当前 Launcher 主题相近的 Weather 方案。本次只研究替代方向，不恢复已终止的历史执行范围，不修改应用或操作设备。

## 现有证据

当前 Launcher 是黑白六宫格，无持续动画与专属 timer，见 [034 Spec](../../034-radial-launcher/spec.md)。原 Weather 0.2.0 的历史首次启动为 6.554 s；联网活动窗口曾测到 4–6 FPS，另有字体缓存条件下 7–8 FPS 的对照，不能混作当前固件测量。详见[原性能记录](2026-10-06-storage-round-runtime.md)。旧包启动包含 GUI 解析、资源与 JS 加载；仅换颜色不能据此推导启动变快。历史字形缓存对照证明文字绘制成本也是重要因素。

## 一手来源与适用性

| 方案 | 核实事实 | ESPocket 适用性 |
| --- | --- | --- |
| [ThingPulse Weather Station](https://github.com/ThingPulse/esp8266-weather-station) | ESP8266、OLED、Arduino；[示例源码](https://github.com/ThingPulse/esp8266-weather-station/blob/master/examples/WeatherStationDemo/WeatherStationDemo.ino) 用 Meteocons 字体绘制单色天气及三个可见预报项，每 20 分钟更新数据；示例文件 MIT | 最适合借鉴单色信息布局；不是可直接安装的 Brookesia 包。原示例有自动滑页、目标 30 FPS，不能宣称原样就是按需刷新 |
| [Weather Icons](https://github.com/erikflowers/weather-icons) | README 列出 222 个天气图标，提供字体与 SVG；图标 SIL OFL 1.1、代码 MIT、文档 CC BY 3.0 | 适合选择少量单色天气图标，构建时转换为 LVGL 字体或固定尺寸资源；无需引入网页 CSS |
| [Bodmer/OpenWeather](https://github.com/Bodmer/OpenWeather) | ESP32/ESP8266/RP2040 Arduino 天气客户端；TFT 示例依赖 TFT_eSPI 与 LittleFS | 数据客户端参考，界面非首选；不能直接替换现有 Runtime 包 |
| [Aura](https://github.com/graceakatsu/aura-weather) | README：ESP32 CYD 2.8 英寸、LVGL 9.2.2、Arduino 与 TFT_eSPI；代码 GPL 3.0，图标另有许可 | 可参考完整天气设备组织，但缺少圆屏与 ESPocket 适配，不能据 README 判断更轻或更快 |
| [Makin-Things/weather-icons](https://github.com/Makin-Things/weather-icons) | 64×48 SVG，静态与动画两套，[MIT](https://github.com/Makin-Things/weather-icons/blob/main/LICENSE) | 原图多为彩色，优先级低于单色图标；动画不符合本次减轻绘制的目标 |

## 推荐方向

复用 ThingPulse 的信息密度和 Weather Icons 的少量单色图标，在既有 Brookesia App 生命周期内实现面向 466px 圆屏的天气页。首屏显示城市、天气、大温度、最高／最低及三项预报；第二页显示湿度、风与降水等详情，采用松手翻页而非长列表连续滚动。跟随现有黑白主题，避免整屏背景图片、渐变、阴影及持续动画。

启动先显示有时间戳的缓存数据，网络请求完成后只更新变化字段；建议以 15–30 分钟为刷新策略讨论起点，提供手动刷新与过期标记。继续使用原有 Open-Meteo 数据来源可减少迁移变量，实际网络契约需在实施时核对。

Native App 是可评估的性能优先方向，可避开此 App 的运行时 JS 与大型声明文档加载；精简 Runtime App 也可候选。两者的具体资源、启动与刷新收益均未实测，不能承诺 FPS 或启动时限。实施前需明确保留的数据与交互范围，并以同机首次打开、缓存打开、翻页与刷新测量验收。

本次核查找到可复用布局、图标和客户端，未找到已验证可直接替换、且符合当前 Launcher 主题的 ESPocket 天气安装包。
