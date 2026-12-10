# PROJECT_STATUS · StudyMate

版本：0.2.0（第二阶段进行中）
更新时间：2026-12-10
项目路径：`C:\Users\浪伊\Desktop\StudyMate`

---

## 一、当前状态一句话

**代码与自动化测试全部通过，真实学习通链路卡在“未登录”这一步**，等待你本人登录后即可完成真实题目提取校准。

| 阶段 | 状态 |
|---|---|
| 第一阶段：项目搭建、模块实现、面板、MCP | ✅ 完成 |
| 第二阶段：真实环境联调 | 🟡 进行中（浏览器链路已验证，学习通内容读取被登录阻断） |

---

## 二、本轮（第二阶段）实际做的事

### 2.1 代码修复与增强

| 改动 | 文件 | 为什么 |
|---|---|---|
| 消除登录页假题目 | `chaoxing/parser.py` | 真实登录页被误报 2 道题（JS 代码被当题干） |
| 新增 `strict` 严格模式 + 题干去重 | `chaoxing/parser.py` | 只在判定为作业页时才解析，避免误报 |
| 新增 `count_hint()` 读“共 N 题” | `chaoxing/parser.py` | 用于对比“页面有多少题”和“提取到多少题” |
| iframe 深度提取 | `chaoxing/adapter.py` | 学习通作业常把题目放在 iframe |
| 提取结果带 `expected/match/gap` | `chaoxing/adapter.py` | 让“漏题”可见，而不是静默少给 |
| 新增 `tabs()` / `wait_ready()` | `browser/browser_controller.py` | 列标签页；读 DOM 前等动态内容就绪 |
| 工具统一返回 `{ok,tool,data\|error}` | `mcp_server/tools.py` | 结构统一、参数校验、错误可读 |
| AI 二次核对 `verify()` | `ai/answer_analyzer.py` | 对低置信度题再问一遍，可更正结论 |
| 新增 `/api/tabs` `/api/history` `/api/export` | `web/app.py` | 标签页、历史记录、导出 JSON |
| 面板加导出/历史按钮 | `web/templates/index.html` `static/app.js` | 对应上一条 |

### 2.2 新增诊断与校准脚本

| 脚本 | 用途 |
|---|---|
| `scripts/diag_real.py` | 打印真实页面状态 + 解析数量 + 枚举 iframe + 可选保存 HTML |
| `scripts/calibrate.py` | 真实作业页校准：页面题数 vs 提取数，保存 calibration.html |
| `scripts/panel_integration.py` | 面板 8 个接口端到端 |
| `scripts/mcp_tools_audit.py` | 10 个 MCP 工具逐项审计（含负例） |

---

## 三、测试结果（本轮实测）

```
pytest tests -q            → 24 passed
compileall                 → 通过
mcp_smoke.py               → 6/6 OK（含参数校验、未知工具拒绝）
mcp_tools_audit.py         → 10/10 符合预期
panel_integration.py       → 8/8 通过
```

详见 `TEST_REPORT.md`。

---

## 四、真实环境联调结果

| 检查项 | 结果 | 证据 |
|---|---|---|
| Edge 是否安装 | ✅ | `msedge.exe` 158.0.4370.61 |
| 调试端口 | ✅ | 9222 开放，`/json/version` 正常 |
| CDP 连接 | ✅ | `connect_over_cdp` 成功 |
| 当前标签页 | ✅ | 1 个：`mooc1.chaoxing.com` |
| 页面标题/URL | ✅ | 超星慕课 / https://mooc1.chaoxing.com/ |
| 正文 + DOM 元素 | ✅ | 19 个元素，含选择器与坐标 |
| 截图 | ✅ | 170 KB JPEG |
| 滚动 | ✅ | `scrolled 300` |
| 点击 | ✅（负例） | 不存在的选择器 → 10s 超时并返回明确错误 |
| 动态加载等待 | ✅ 实现 | `wait_ready()` 先等 networkidle，超时退化 |
| 断线提示 | ✅ | `ECONNREFUSED 9222` → 提示先启动调试 Edge |
| 不影响日常浏览器 | ✅ | 独立 `edge_profile/`，不动用户日常配置 |
| **真实课程列表** | ⛔ 未验证 | 未登录，302 到登录页 |
| **真实作业列表** | ⛔ 未验证 | 同上 |
| **真实题目提取** | ⛔ 未验证 | 同上，见 `extraction_report.md` |

---

## 五、安全与合规

- 不保存账号密码；登录由本人在浏览器完成。
- 不绕过验证码、不破解权限、不伪造提交。
- 不自动作答、不自动提交。
- 密钥优先环境变量；`public_settings()` 输出 `***`；日志不含密钥。
- 调试浏览器使用独立 profile。
- 新增：工具层参数校验，空选择器/未知工具直接拒绝（已测试）。

---

## 六、需要你做的事（唯一阻塞点）

1. 看那个已经打开的 Edge 窗口（标题 `超星慕课`），**登录学习通**（扫码或账号）。
2. 登录后随便打开一次**作业详情页**。
3. 告诉我「好了」，我执行：

```
python scripts/calibrate.py
```

然后我会用真实 DOM 修选择器，把 `extraction_report.md` 的空表填满，并重新打包 zip。

---

## 七、下一轮待办

1. 用真实作业页校准题目容器/选项/图片题规则（阻塞中）。
2. 图片题支持：提取 `img[src]` 写入 `stem_images`。
3. 作业列表页真实 URL 结构确认（不同学校入口不同）。
4. 面板增加“题目 ↔ 页面元素”高亮联动。
5. 若需要，再做 PyInstaller 便携打包。
