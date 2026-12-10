# DEVELOPMENT_AUDIT · StudyMate

审计时间：2026-12-10
审计方式：直接读取磁盘文件 + 静态扫描 + 运行验证（不采信上一阶段报告）

---

## 一、文件清单（实际扫描结果）

| 类别 | 文件数 | 说明 |
|---|---|---|
| Python 业务模块 | 11 | `browser/`(2) `chaoxing/`(2) `ai/`(2) `database/`(1) `config/`(1) `web/`(1) `mcp_server/`(2)、`main.py` |
| Python 脚本 | 7 | check_deps / api_smoke / mcp_smoke / diag_real / calibrate / panel_integration / mcp_tools_audit |
| 测试 | 4 | test_parser / test_parser_strict / test_database / test_ai |
| 前端 | 3 | index.html / style.css / app.js |
| 批处理 | 3 | install.bat / start.bat / start_edge.bat |
| 文档 | 4 | README.md / PROJECT_STATUS.md / DEVELOPMENT_AUDIT.md / TEST_REPORT.md |
| 打包 | 1 | StudyMate.zip |

代码量：Python 约 2100 行（不含空 `__init__.py`），前端约 26 KB。

---

## 二、占位/桩函数检查

扫描 `TODO|FIXME|NotImplemented|^\s*pass$|mock|fake|dummy`：

| 位置 | 命中 | 判定 |
|---|---|---|
| `model_client.py:13` `pass` | 在 `except Exception: pass` 里 | 合法 |
| `model_client.py:68` `pass` | JSON 解析失败后继续尝试下一个策略 | 合法 |
| `browser_controller.py` 5 处 `pass` | 均为清理/容错分支 | 合法 |
| `server.py` 4 处 `pass` | 写 stdout 失败、循环关闭等容错 | 合法 |
| `web/app.py` 1 处 `pass` | 读取页面信息失败容错 | 合法 |

**结论：无空函数、无假数据、无 TODO 占位。** 10 个 MCP 工具都指向真实实现（`mcp_server/tools.py` → adapter/controller/db）。

---

## 三、密钥安全

- 扫描 `sk-[A-Za-z0-9]{10,}` 与 `api_key="…"`：**0 命中**。
- `config/settings.py` 逻辑：优先读环境变量 `DEEPSEEK_API_KEY` / `OPENAI_API_KEY`；
  若存在环境变量，`save_settings()` 会把磁盘上的 `ai_api_key` 清空。
- 日志：`db.log()` 只写操作描述，不写请求头或密钥；`public_settings()` 把密钥显示为 `***`。
- ⚠️ 风险点：面板「设置」页填写 Key 且**没有**环境变量时，会以明文写入 `config/settings.json`（README 已声明）。

---

## 四、依赖完整性

`requirements.txt` 8 项，实际安装并导入验证：

```
playwright OK / fastapi 0.115.6 / uvicorn 0.32.1 / httpx 0.28.1
jinja2 3.1.4 / pytest 8.3.4 / pydantic 2.14.4
```

未安装 `pytest-asyncio` 的插件默认行为会导致弃用警告，已在 `pytest.ini` 设置
`asyncio_default_fixture_loop_scope = function` 消除。

**不需要** `playwright install`：只使用 `connect_over_cdp` 连接本机 Edge，不下载 Chromium。

---

## 五、启动脚本检查

| 脚本 | 检查结果 |
|---|---|
| `install.bat` | `chcp 65001`、检查 python、失败给镜像提示 —— 正常 |
| `start.bat` | 先开浏览器再 `python main.py web` —— 正常 |
| `start_edge.bat` | 调 `main.py edge` —— 正常 |

⚠️ 未在纯净机器上双击验证（本机依赖已装好）。首次使用需 Windows 防火墙放行 127.0.0.1:8760。

---

## 六、本轮审计发现并修复的真实问题

| # | 问题 | 发现方式 | 修复 |
|---|---|---|---|
| 1 | 登录页被误解析出 2 道“题目”（把 JS 和登录文案当题干） | 真实登录页跑 `diag_real.py` | 移除 `其他` 关键词、加 `_looks_like_junk`、加 `strict` 模式、题干去重 |
| 2 | MCP 在 Windows 完全无响应 | `mcp_smoke` 挂起 | 弃用 `connect_read_pipe`，改线程读 stdin + `call_soon_threadsafe` |
| 3 | 本地 HTTP 请求 502 | `api_smoke` 报错 | 系统代理劫持 127.0.0.1 → 脚本显式 `ProxyHandler({})` |
| 4 | 未登录判定错误（首页显示“登录”却报已登录） | 真实页面验证 | 正文特征判断（有“登录”无“退出”/“我的课程”） |
| 5 | 工具返回结构不统一、参数无校验 | 代码审查 | 统一 `{ok, tool, data\|error}`，集中必填校验 |
| 6 | 无 iframe 支持 | 需求 | `extract_questions(deep=True)` 合并所有 frame 去重 |
| 7 | 无法判断提取是否完整 | 需求 | `count_hint()` 读“共 N 题”并与提取数对比 |
| 8 | 我的一次 PowerShell 文本替换把 `web/app.py` 写入 BOM 导致语法错误 | 编译检查 | 重写该文件并 `ast.parse` 复核 |

---

## 七、仍未完成 / 未验证（如实记录）

| 项 | 状态 | 原因 |
|---|---|---|
| 真实课程列表读取 | **未验证** | 调试 Edge 未登录，访问课程页被 302 到 passport2 登录页 |
| 真实作业列表（状态/截止） | **未验证** | 同上 |
| 真实作业页题目提取 | **未验证** | 同上；`extraction_report.md` 已记录为 BLOCKED |
| 图片题 / 富文本编辑器 | 未验证 | 需要真实页面样本 |
| 滚动懒加载后的 DOM | 部分实现 | `wait_ready()` + 手动 `browser_scroll`，未在真实长页面验证 |
| 点击/填表在真实作业页 | 未验证 | 避免在真实作业页误触提交 |
| 自动作答 / 自动提交 | **不实现** | 超出定位；由本人完成 |
| 打包 exe | 未做 | 依赖浏览器，建议脚本运行 |
