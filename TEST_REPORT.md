# TEST_REPORT · StudyMate

执行时间：2026-12-10（Windows 交付版）
环境：Windows 11 · Python 3.12.14 · venv `.venv` · Edge 158.0.4370.61

---

## 一、总览

| # | 测试 | 结果 |
|---|---|---|
| 1 | 依赖安装（venv） | ✅ 通过 |
| 2 | Python 语法检查 | ✅ 通过 |
| 3 | 单元测试 | ✅ 24 passed |
| 4 | 数据库读写 | ✅ 通过（6 张表） |
| 5 | Playwright 连接 Edge | ✅ 通过（CDP 9222） |
| 6 | FastAPI 启动 | ✅ 通过（8760） |
| 7 | API 接口联调 | ✅ 8/8 |
| 8 | MCP 协议端到端 | ✅ 7 项 |
| 9 | 10 个 MCP 工具审计 | ✅ 10/10 |
| 10 | AI 接口真实调用 | ⛔ 未验证（无有效 Key） |
| 11 | 前端页面 | ✅ 通过（3 张真实截图） |
| 12 | install / start / stop 脚本 | ✅ 实机跑通 |
| 13 | 真实学习通题目提取 | ⛔ 未验证（未登录） |

---

## 二、详细结果

### 1. 依赖与语法

```
python scripts/check_deps.py
playwright OK / fastapi 0.115.6 / uvicorn 0.32.1 / httpx 0.28.1
jinja2 3.1.4 / pytest 8.3.4 / pydantic 2.14.4

python -m compileall -q ...
exit=0
```

### 2. 单元测试

```
$ .venv\Scripts\python.exe -m pytest tests -q
........................                                                 [100%]
24 passed in 0.31s
```

### 3. 数据库

`scripts/setup_check.py --fix-db` 输出：

```
[ OK ] SQLite 数据库 —— ...\data\studymate.db（6 张表）
```

### 4. 浏览器连接

```
[ OK ] Microsoft Edge —— C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe
[ OK ] 调试端口 9222 —— 已开放（可以直接连接）
api/status → connected=True, version=Edg/158.0.4370.61, tips=[]
```

### 5. 面板接口

```
[OK] health        200 {'ok': True, 'service': 'StudyMate', 'version': '0.1.0'}
[OK] status        connected=True cdp=True
[OK] action.goto   200 超星慕课
[OK] page          title='超星慕课' elements=14
[OK] screenshot    200 170KB jpeg=True
[OK] chaoxing.state kind=unknown need_login=True
[OK] chaoxing.extract count=0
[OK] logs          9 条
== 8/8 通过 ==
```

### 6. MCP

```
[OK] initialize -> {'name': 'studymate', 'version': '0.1.0'}
[OK] tools/list -> 10 个工具
[OK] browser_status -> edge_found=True connected=True tabs=1
[OK] browser_get_page -> title='超星慕课' elements=9
[OK] 空选择器被拒绝 -> 参数 selector 必填且必须是非空字符串
[OK] 未知工具被拒绝 -> 未知工具：no_such_tool
[OK] shutdown
```

### 7. 10 个工具审计

```
OK  browser_status / browser_get_page / browser_screenshot / browser_scroll
ERR browser_click（不存在选择器，预期失败）
OK  chaoxing_get_courses（count=0, need_login=true，如实返回）
OK  chaoxing_get_assignments / chaoxing_get_assignment_detail / chaoxing_extract_questions
ERR ai_analyze_questions（无题目时拒绝，预期）
== 10/10 符合预期 ==
```

### 8. 脚本实机测试

**install.bat**（真实输出节选）：

```
[ OK ] using existing venv .venv
[ OK ] venv Python 3.12.14
[ OK ] dependencies installed
[ OK ] playwright ready (uses local Edge, no browser download)
[ OK ] Python 依赖 —— playwright / fastapi / uvicorn / httpx / jinja2 均已安装
[ OK ] SQLite 数据库 —— 6 张表
```

**start.bat**：

```
[ OK ] 端口空闲 → 启动 → 浏览器自动打开 http://127.0.0.1:8760
api/status → connected=True, version=Edg/158.0.4370.61
```

**stop.bat**：

```
[ OK ] 已停止 控制面板：python (PID 12904)
[ OK ] 无残留 MCP Server
[ OK ] StudyMate 服务已全部停止
（停止后端口 8760 → False）
```

### 9. 前端

`scripts/capture_docs.py` 真实抓图（1440×900）：

```
panel_home.png      215 KB
panel_settings.png   66 KB
panel_logs.png       32 KB
```

首页显示：Edge 已安装 / 运行中 / 端口 9222 已开放 / 版本 Edg/158.0.4370.61 / 已连接 / 当前页「超星慕课」+ 实时截图。

---

## 三、未验证项及原因

| 项 | 状态 | 原因 |
|---|---|---|
| AI 真实调用 | ⛔ 未验证 | 本机没有有效 API Key；未伪造成功响应 |
| 真实课程/作业/题目提取 | ⛔ 未验证 | 调试 Edge 未登录，`need_login=true` |
| 真实题型识别率 | ⛔ 未验证 | 无真实作业页样本 |
| 图片题 / 富文本 | 未实现 | 需要真实样本才能定规则 |

> 说明：`chaoxing_extract_questions` 在登录页返回 `count=0` 且带 `page_kind`，属于**正确行为**，不是失败；但没有真实数据，就不能标记"通过"。

---

## 四、修复过程中遇到的问题（本轮）

| 问题 | 现象 | 修复 |
|---|---|---|
| app.py 语法损坏 | `unexpected indent` | 补回函数定义 + `compile()` 校验 |
| bat 中文乱码 | `'oProfile' is not recognized` | 批处理改 ASCII |
| ps1 中文乱码 | 输出乱码 | UTF-8 BOM |
| wmic 不存在 | 清理 MCP 失败 | 改用 Get-CimInstance |
| Store 假 python | 版本号为空 | 复用 venv / 探测真 python / 指引关闭别名 |
| CDP 版本被代理劫持 | "CDP 无响应" | `ProxyHandler({})` |
| Python 输出乱码 | cmd GBK | `sys.stdout.reconfigure` |

---

## 五、如何复现测试

```bat
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe scripts\setup_check.py
.venv\Scripts\python.exe scripts\mcp_smoke.py
.venv\Scripts\python.exe scripts\mcp_tools_audit.py
:: 面板需先启动
.venv\Scripts\python.exe scripts\panel_integration.py
```
