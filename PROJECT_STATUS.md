# PROJECT_STATUS · StudyMate

版本：0.5.0（双模式）
更新时间：2026-12-10
仓库：https://github.com/wen8137312-hue/WEN

---

## 一、当前状态

| 项目 | 状态 |
|---|---|
| 模式 A 正式作业辅助 | ✅ 已实现（读取/分析/核验/审核/复制/定位） |
| 模式 B 练习题全自动 | ✅ 已实现（自动填写/核对/评分），**学习通域名硬拦截** |
| 双模式入口与闸门 | ✅ 已实现（真实浏览器验证，403 拦截实测） |
| 任务引擎（进度/暂停/恢复/取消/重试/断点） | ✅ 已实现 |
| 课程资料检索（PDF/DOCX/PPTX） | ✅ 已实现 |
| 错题本 | ✅ 已实现 |
| 智能复制（单题/已确认/按题型） | ✅ 已实现 |
| 页面定位高亮（只读） | ✅ 已实现 |
| 真实学习通题目提取 | ⛔ 未验证（未登录） |
| 真实 AI 分析 | ⛔ 未验证（无 API Key） |

---

## 二、本轮新增

| 文件 | 说明 |
|---|---|
| `practice/guard.py` | 模式 B 闸门：chaoxing 全子域硬拦截、localhost/白名单放行、fail-closed |
| `practice/page.py` | 本地练习页（5 种题型 + 答案键 + 读取作答 JS） |
| `practice/filler.py` | 自动填写 + 回读 + 与答案键比对评分 |
| `materials/store.py` | PDF/DOCX/PPTX/TXT/MD 抽取、分块、bigram 检索、上下文拼装 |
| `task/export.py` | 单题/批量/按题型导出、防错 precheck、题型统计 |
| `chaoxing/locate.py` | 页面定位高亮（只改 CSS，不写不点） |
| `/practice`、`/api/mode`、`/api/practice/fill` | 模式 B 接口 |
| `/api/materials/*`、`/api/task/{id}/export\|precheck\|summary`、`/api/mistakes/*`、`/api/locate` | 新增业务接口 |
| `web/static/mode.js`、`materials.js` | 双模式入口、资料库、错题本前端 |
| `tests/test_practice_guard.py`、`test_practice_fill.py`、`test_materials.py`、`test_export.py` | 新增 32 个用例 |

---

## 三、本轮修复的真问题

| # | 问题 | 现象 | 修复 |
|---|---|---|---|
| 1 | 短文档被丢弃 | 24 字的 `.md` 笔记导入失败 | `chunk_text` 短文档整段保留（阈值 30→8/20） |
| 2 | `mode` 列缺失 | 旧库 `no such column: mode` | `ensure_job_tables` 自动 ALTER 补列 |
| 3 | 中文查询参数报错 | `UnicodeEncodeError: ascii` | 验收脚本改用 `urllib.parse.quote` |
| 4 | 同步 Playwright 内调 `asyncio.run` 冲突 | `cannot be called from a running event loop` | 测试改全异步 `async_playwright` |
| 5 | 测试间事件循环污染 | 后续用例 `There is no current event loop` | `get_event_loop()` → `asyncio.run()` |
| 6 | `mode` 替换误改 `resume()` | 缩进错误导致模块无法导入 | 精确定位并修正 |

---

## 四、测试结果（本轮真实输出）

```
pytest tests -q                → 64 passed
scripts/feature_check.py       → 13 通过 / 0 失败（任务数据 SIMULATED）
scripts/mode_b_e2e.py          → 6 通过 / 0 失败（真实浏览器 + 真实练习页）
```

模式 B 端到端（真实浏览器）：

```
[OK] 打开本地练习页  StudyMate 本地练习页
[OK] 模式闸门判定（本机）  gate=local
[OK] 自动填写  written=5/5
[OK] 自动核对与评分  score=5/5
[OK] 读到真实页面状态  q1=B q2=AC
[OK] 学习通页面被拒绝自动填写  HTTP=403
```

---

## 五、模式边界（代码级）

- `practice/guard.py` 中 `BLOCKED_SUFFIXES` 包含 `chaoxing.com` 及全部子域；
- 判定顺序：先查屏蔽（拒绝）→ 再查本机（放行）→ 再查白名单 → 默认拒绝；
- 即使把 `mooc1.chaoxing.com` 写进 `practice_allowlist` 也会被拒绝（有单测覆盖）；
- 面板横幅在每次切换模式/刷新时显示**目标页面 + 闸门判定结果**。

---

## 六、未验证 / 未完成

| 项 | 状态 | 原因 |
|---|---|---|
| 真实学习通题目提取 | ⛔ 未验证 | 调试 Edge 未登录 |
| 真实 AI 分析效果 | ⛔ 未验证 | 无有效 Key；单测用 FakeAnalyzer，只验证状态机 |
| 模式 B 在其他练习站 | ⛔ 未验证 | 只在本机练习页与学习通域名（拒绝）验证过 |
| 图片题 / 富文本 | 未实现 | 需真实样本 |
| 自动提交 | **不实现** | 任何模式都不做 |

---

## 七、下一步

1. 登录学习通 → 打开作业详情 → 提取真实题目（校准 `parser.py`）。
2. 配置 `DEEPSEEK_API_KEY` → 跑真实「一键分析」。
3. 如要在自家练习站用模式 B，把域名加入 `practice_allowlist`。
