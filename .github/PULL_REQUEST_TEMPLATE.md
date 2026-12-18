## 问题总览（四要素必填）

- **解决什么问题**：
- **现状（修前）**：
- **预期（修后）**：
- **修复依据**：（源码 `file:line` / UE 5.7 引擎机制 / Lyra 对标 / 对应 Issue 链接）

---

## 关联 Issue

- Ref #（待 Review 通过后由维护者合并并关闭对应 Issue）

---

## 改动摘要与防回归说明

- **核心修改文件**：
- **边界兼容性核查**：（Authority vs Client、复合状态、既有子类兼容性）

---

## 提交前对抗性自查清单（必勾）

- [ ] **单点收口与 Lyra 对齐**：无兜底补丁、无充血逻辑；网络/安全校验收口在组件层（未扩散至多个 Handler 子类）；Lease 先施加 Effects/Tags 再 `GiveAbility`
- [ ] **唯一收口函数库与分层 DAG**：所有跨模块换算/几何/计分/清洗/视觉数学/Editor 构建均调用项目 `01-core-architecture.md §1.2` 声明的唯一收口函数库（零新增硬编码魔数与重复公式），且无 `L0–L4 -> L5` 或 `L2 -> L3` 反向 `#include`
- [ ] **关键条件注释**：所有新增/修改的 `if` 守护条件均已附行内注释（说明为何判断 / 防何种竞态或越权）
- [ ] **本仓原生自动化测试**：已在目标仓库的 `DeveloperTool` `*Tests` 模块补齐 `BEGIN_DEFINE_SPEC` 防复发用例且 0 Warning
- [ ] **编译与联机回归**：`Editor Win64 Development` 0 Error / 0 Warning；涉及网络/GAS/移动/战斗改动已过 30Hz Dedicated Server 回归且 `server.log` 0 异常
