已按阻塞结论完成一轮返工，保持 Draft、未合并/发布/烧录，未改写历史。

- Watch Face 扩展增加 Active/Failed/Unloaded 状态，覆盖 tick、interact、hit_regions、bindings、display_changed 异常隔离；失败时清理 binding/audio/手势区域，切换普通表盘并提交持久化选择；stop 路径调用 unload 且捕获异常。
- 修复 standalone Host fixture 重复符号，默认核心构建 metadata 明确 `profile=standalone,count=0,redistributable=true`。
- 增加 fail-closed artifact policy：public/standalone allowlist；private 必须 `count>0,redistributable=false`；upload/Catalog/BPK/release/screenshot public handoff 拒绝私有候选。upload workflow、integration candidate、built-in staging、BPK、release、screenshot 已接入；私有 staging 提供显式校验。
- 验证通过：`python3 firmware/components/shell_circular/test/test_watch_face.py`；48 项 focused artifact/candidate tests；8 项 screenshot/Candidate tests；Python compile；`git diff --check`。
- 全量 integration 曾发现并修正 direct-script import 与旧 fixture metadata；完整 suite 中仍有历史 IDF build 外部环境失败（idf.py 返回非零），未将其伪报为通过。
- 尚未提交新 commit，也未重新执行私有组合固件构建；需要在可用 IDF 工具链中完成当前 HEAD 的 build/组合证据后再提交。
- 人工剩余：真机触摸/显示/音频、第三方素材与角色声音授权、公开发行许可、私有素材再分发判断、约 0.9% App 余量产品决策、Git 历史清理授权。
