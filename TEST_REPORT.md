# TEST_REPORT · StudyMate

执行时间：2026-12-10
环境：Windows 11 · Python 3.12.14 · Edge 158.0.4370.61 · Playwright 1.49（connect_over_cdp）

---

## 一、总览

| 测试集 | 结果 | 说明 |
|---|---|---|
| 单元测试（pytest） | ✅ 24 passed | 解析 / 数据库 / AI 规整 |
| 语法编译（compileall） | ✅ 通过 | 全部 .py |
| MCP 协议端到端 | ✅ 6/6 | 握手 / 列表 / 真实调用 / 参数校验 / 未知工具 / 关闭 |
| MCP 10 工具审计 | ✅ 10/10 符合预期 | 含 2 个刻意的失败用例 |
| 面板 ↔ 浏览器联调 | ✅ 8/8 | 真实 HTTP + 真实 Edge |
| 真实学习通页面提取 | ⛔ BLOCKED | 未登录，见 extraction_report.md |

---

## 二、单元测试

```
$ python -m pytest tests -q
........................                                                 [100%]
24 passed in 0.35s
```

覆盖点：

- `test_parser.py`（7）：课程、作业（状态/截止）、单选、填空、页面类型、域名判断、payload
- `test_parser_strict.py`（6）：登录页 0 假题、单关键词不判定、真实作业 2 题、同题干去重、junk 检测
- `test_database.py`（3）：课程 upsert 不重复、作业关联课程、题目 JSON 往返、分析置信度、日志倒序
- `test_ai.py`（8）：提示词包含题干与选项、JSON 抽取（纯/围栏/噪音）、非法输入报错、缺题补位、置信度裁剪、dict 包装

---

## 三、MCP 协议端到端

```
$ python scripts/mcp_smoke.py
[OK] initialize -> {'name': 'studymate', 'version': '0.1.0'}
[OK] tools/list -> browser_status, browser_get_page, browser_screenshot, browser_click,
                   browser_scroll, chaoxing_get_courses, chaoxing_get_assignments,
                   chaoxing_get_assignment_detail, chaoxing_extract_questions, ai_analyze_questions
[OK] browser_status -> edge_found=True connected=True tabs=1
[OK] browser_get_page -> title='超星慕课' elements=9
[OK] 空选择器被拒绝 -> 参数 selector 必填且必须是非空字符串
[OK] 未知工具被拒绝 -> 未知工具：no_such_tool
[OK] shutdown
```

---

## 四、10 个 MCP 工具真实调用

```
$ python scripts/mcp_tools_audit.py
OK  browser_status                    2927ms  edge_found=true, connected=true
OK  browser_get_page                  1110ms  title=超星慕课, elements=19
OK  browser_screenshot                 117ms  jpeg base64
OK  browser_scroll                     207ms  scrolled 300
ERR browser_click                    10014ms  TimeoutError（选择器不存在，预期）
OK  chaoxing_get_courses              3417ms  count=0, need_login=true（未登录，如实返回）
OK  chaoxing_get_assignments             6ms  count=0
OK  chaoxing_get_assignment_detail    3214ms  超星慕课
OK  chaoxing_extract_questions          16ms  count=0, page_kind=unknown
ERR ai_analyze_questions                 0ms  ToolError：还没有题目（预期）

== 汇总：10/10 符合预期 ==
```

判定标准：**期望成功**的工具必须 `ok=true`；**期望失败**的工具（不存在的选择器、无题目）必须 `ok=false` 且带明确错误信息。

---

## 五、面板 ↔ 浏览器联调（真实 HTTP + 真实 Edge）

```
$ python scripts/panel_integration.py
[OK] health        200 {'ok': True, 'service': 'StudyMate', 'version': '0.1.0'}
[OK] status        connected=True cdp=True
[OK] action.goto   200 超星慕课
[OK] page          title='超星慕课' elements=14
[OK] screenshot    200 170739B jpeg=True
[OK] chaoxing.state kind=unknown need_login=True
[OK] chaoxing.extract count=0
[OK] logs          5 条
== 8/8 通过 ==
```

新增接口单独验证：`/api/tabs` 200、`/api/history` 200、`/api/export?kind=questions` 200。

---

## 六、不能运行的测试（明确说明）

| 测试 | 为什么不能跑 |
|---|---|
| 真实课程/作业/题目提取断言 | 调试 Edge 无学习通登录态；访问 `/visit/interaction` 被 302 到 `passport2.chaoxing.com/login`。按你的要求，登录由你本人完成，我不接触账号密码，也不做登录自动化。 |
| 真实作业页点击/填表 | 需在真实作业页操作，有误触提交风险；且未登录无法进入。 |
| 图片题 / 富文本 / iframe 题目识别 | 需真实页面样本，当前只有登录页样本。 |

**没有把上述任何一项记为“通过”。**

---

## 七、已知环境依赖问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 脚本退出时 `RuntimeError: Event loop is closed` | Playwright 与 Proactor 事件循环清理顺序 | 不影响功能；已在脚本里加 `ctrl.close()` |
| 面板 502 | 系统代理转发 127.0.0.1 | 代理设置里排除 `127.0.0.1;localhost`，或给脚本设 `NO_PROXY` |
| `pip install` 清华源失败 | 该镜像当前不可用 | 用官方源 |

---

## 八、下一轮测试计划（需你配合）

1. 你登录学习通并打开一次作业详情页。
2. 我执行 `python scripts/calibrate.py`：
   - 读页面“共 N 题” → 与提取数对比；
   - 保存 `data/calibration.html` 与 `data/questions_last.json`；
   - 按真实 DOM 修 `chaoxing/parser.py` 选择器，直到数量一致。
3. 把结果写入 `extraction_report.md`（覆盖 BLOCKED 状态）。
