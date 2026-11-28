# Launcher artwork

项目自有几何线条 SVG，生成透明 64×64 PNG。未调用图像生成 API。安装 Node.js 与 `sharp` 后，从仓库根目录运行：

```sh
node scripts/firmware/icons/generate.cjs
```

构建消费维护的输出，不要求 Node。`manifest.json` 记录 SVG、PNG 与生成 header 的 SHA-256；host checks 验证这些字节。Shell 固定入口和通用 fallback 编译为 4bpp alpha palette 资源；Native App 图标属于各自 `resources/launcher`，manifest 声明 `launcher_icon` 和 `images/index.json`，产品装配只 staging `res/`，不把源 SVG 或说明文件装入设备。

深色承托底维持黑白图标在两个主题下的对比；Calculator 的源 SVG 位于 App 自有的 `resources/launcher/source/`，生成到 `src/res/images/`，由原有 `profile.json` 的 `launcher_icon` 与 imageSet 加载；源码不进入 Runtime 包。其余 Runtime／Store App 的自有图标保持原样。生成器不接管 App identity、启动与安装事实。
