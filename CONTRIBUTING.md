# maplebreak 工程协作与 PR / Issue / 测试规范

本组织下所有 UE5 C++ 联机工程与 Maple 插件仓库遵循以下统一工程标准：

1. **Issue 与 PR 四要素先行**：顶部必须显式写出 **「解决什么问题 / 现状 / 预期 / 修复依据」**，再展开复现用例、取证、拟改清单、风险评估与验证实证。
2. **多仓分治**：`MapleGAS / MapleInput / MapleCombat / MapleInventory` 插件底座缺陷必须在对应插件仓立项、修复、通过本仓原生 `DeveloperTool` `*Tests` 用例与下游 30Hz DS 验证合入后，再定点同步至游戏业务仓。
3. **Lyra 对齐与 Maple 三步复用**：优先纯数据资产配置 → 其次复用插件虚钩子 / Fragment / DamageOutcome → 仅通用底座缺口才改插件源码；严禁兜底补丁、充血复合 GA、跨层手写 `SetLooseGameplayTagCount` 或进程级 `static TMap`。
4. **代码与测试卫生**：新增/修改的关键 `if` 守护条件必须附行内注释；提交前执行对抗性防回归自查；改代码必配原生防复发自动化测试，坚持 `0 Error / 0 Warning / server.log 0 异常` 硬门禁。
5. **架构知识体系基线**：全部 UE5 工程与 Maple 扩展必须遵循组织级架构规范 [`docs/UE-ARCHITECTURE-STANDARD.md`](docs/UE-ARCHITECTURE-STANDARD.md)（`UE-ARCH-STD` / `UE-KS-1`~`UE-KS-7`），各游戏仓库在 `docs/architecture/*-architecture-spec.md` 中维护其项目级特化契约。
