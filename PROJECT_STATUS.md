# PROJECT_STATUS · StudyMate

版本：0.6.0（极速辅助：一键处理整份作业 + 答案总表 + 资料分类）
更新时间：2026-12-10
仓库：https://github.com/wen8137312-hue/WEN

---

## 一、当前状态

| 项目 | 状态 |
|---|---|
| 一键处理整份作业（读页面→提取→分析→核验→整理） | ✅ 已实现（`/api/task/quick`） |
| 答案总表（极简 + 详细） | ✅ 已实现（`task/report.py`） |
| 导出 TXT / Markdown / CSV | ✅ 已实现并实测下载 |
| 智能复制（单题/已确认/按题型/带解析） | ✅ 已实现 |
| 页面定位高亮（只读） | ✅ 已实现 |
| 任务引擎（进度/暂停/恢复/取消/重试/断点/历史） | ✅ 已实现 |
| 课程资料分类 + 同课程加权 + 来源标注 | ✅ 已实现 |
| 双模式与学习通硬拦截 | ✅ 已实现（含 iframe 防绕过） |
| 真实学习通题目提取 / 真实 AI 分析 | ⛔ 未验证（未登录 / 无 Key） |

---

## 二、本轮新增

| 文件 | 说明 |
|---|---|
| `task/report.py` | 极简清单、详细 Markdown、CSV，`build()` 统一出口 |
| `web/app.py` | `/api/task/{id}/report`（下载）、`/report_preview`（预览）、`/api/task/quick`（一键整份） |
| `practice/guard.py` | 新增 `check_frames` / `check_target_deep`：任一 iframe 命中学习通即拒绝 |
| `practice/filler.py` | 填写前改用 `check_target_deep`，收集全部 frame URL |
| `database/db.py` | `materials.course` 列（自动 ALTER），读函数带课程 |
| `materials/store.py` | `search/build_context` 支持课程加权（×1.5）与来源标注 |
| `web/templates/index.html` | 首页「一键处理整份作业」按钮、任务页「答案总表」卡片 |
| `web/static/task.js` | 总表预览/导出、一键处理交互 |
| `tests/test_report.py` | 12 个用例：总表、导出、iframe 拦截、课程加权 |

---

## 三、本轮修复

| # | 问题 | 现象 | 修复 |
|---|---|---|---|
| 1 | 测试桩缺少 `frames` | `AttributeError: 'list' object ...` | 桩对象补 `frames = []`，并新增真实帧拦截用例 |
| 2 | iframe 可绕过域名拦截 | 主页面白名单、内部 iframe 是学习通时会放行 | 增加 `check_target_deep`，任一 frame 命中即拒绝 |
| 3 | 资料无课程维度 | 不同课程资料混在一起排序 | 增加 `course` 列与加权检索 |

---

## 四、测试结果（本轮真实输出）

```
pytest tests -q                → 74 passed
scripts/feature_check.py       → 13 通过 / 0 失败
scripts/mode_b_e2e.py          → 6 通过 / 0 失败（真实浏览器 + 本地练习页）
导出接口实测：
  txt 200 attachment; filename="answers.txt"  （第 1 题：B …）
  md  200 attachment; filename="answers.md"   （# 作业答案与解析 …）
  csv 200 attachment; filename="answers.csv"  （表头 10 列）
```

模式 B 回归（帧校验加入后）：

```
[OK] 自动填写 written=5/5
[OK] 自动核对与评分 score=5/5
[OK] 学习通页面被拒绝自动填写 HTTP=403
```

---

## 五、安全边界（代码级）

- `practice/guard.py`：`chaoxing.com` 及全部子域**无条件拒绝**，即使加入白名单；
- `check_target_deep()`：主页面 + 所有 frame 联合校验，防 iframe 套壳；
- 判定顺序：屏蔽 → 本机 → 白名单 → 默认拒绝（fail-closed）；
- 模式 A 全程不写页面：复制走剪贴板，定位只改 CSS；
- 任何模式都不自动提交。

---

## 六、未验证 / 未完成

| 项 | 状态 | 原因 |
|---|---|---|
| 真实学习通题目提取 | ⛔ 未验证 | 调试 Edge 未登录，且我不代登录 |
| 真实 AI 分析 / 二轮核验效果 | ⛔ 未验证 | 无有效 API Key；单测用 FakeAnalyzer 只验证状态机 |
| 题型识别真实准确率 | ⛔ 未验证 | 无真实作业页样本 |
| 图片题 / 富文本题目 | 未实现 | 需真实样本 |
| 资料页码级引用 | 部分实现 | 目前引用到文件名 + 课程 + 片段，未做页码定位 |

---

## 七、下一步（需要你配合）

1. `start.bat` → 启动调试浏览器 → 登录学习通 → 打开作业详情页
2. 首页点「一键处理整份作业」
3. 跑 `scripts/calibrate.py`，我按真实 DOM 校准 `chaoxing/parser.py`
4. 配 `DEEPSEEK_API_KEY` 后跑真实分析，把结果发我，我校准提示词与核验规则
