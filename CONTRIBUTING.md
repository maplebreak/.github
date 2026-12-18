# maplebreak 工程协作与 PR / Issue / 测试规范

本组织下所有 UE5 C++ 联机工程与 Maple 插件仓库遵循以下统一工程标准：

1. **Issue 与 PR 四要素先行**：顶部必须显式写出 **「解决什么问题 / 现状 / 预期 / 修复依据」**，再展开复现用例、取证、拟改清单、风险评估与验证实证。
2. **多仓分治**：`MapleGAS / MapleInput / MapleCombat / MapleInventory` 插件底座缺陷必须在对应插件仓立项、修复、通过本仓原生 `DeveloperTool` `*Tests` 用例与下游 30Hz DS 验证合入后，再定点同步至游戏业务仓。
3. **Lyra 对齐与 Maple 三步复用**：优先纯数据资产配置 → 其次复用插件虚钩子 / Fragment / DamageOutcome → 仅通用底座缺口才改插件源码；严禁兜底补丁、充血复合 GA、跨层手写 `SetLooseGameplayTagCount` 或进程级 `static TMap`。
4. **代码与测试卫生**：新增/修改的关键 `if` 守护条件必须附行内注释；提交前执行对抗性防回归自查；改代码必配原生防复发自动化测试，坚持 `0 Error / 0 Warning / server.log 0 异常` 硬门禁。
5. **RPG / ACT 工程架构规范体系与唯一收口治理**：全部 UE 5.7+ 工程与 Maple 扩展必须遵循组织级模块化架构标准 [`docs/ue-specs/INDEX.md`](docs/ue-specs/INDEX.md)（`UE-SPECS` v2.2，8 大正交领域规范：`UE-CORE` / `UE-COMBAT` / `UE-UI` / `UE-RENDER` / `UE-LEVEL` / `UE-CONTENT` / `UE-ANIM` / `UE-AUDIO`，同资产按正交视角分工零冗余），各游戏仓库在 `docs/architecture/` 下维护 1:1 对应的项目特化规范，并在 `01-core-architecture.md §1.2` 显式声明「`xx` 流程必须使用 `xx` 函数库的 `xx` 函数（唯一收口）」及跨语言静态防回流门禁，严禁散落硬编码魔数、跨层 DAG 倒挂与一次性补丁脚本泛滥。
