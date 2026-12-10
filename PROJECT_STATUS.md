# PROJECT_STATUS · StudyMate

版本：0.3.0（Windows 交付版）
更新时间：2026-12-10
仓库：https://github.com/wen8137312-hue/WEN

---

## 一、当前状态

| 项目 | 状态 |
|---|---|
| 代码与本地测试 | ✅ 全部通过（24 单测 / 8 面板接口 / 10 个 MCP 工具 / MCP 端到端） |
| Windows 一键安装启动 | ✅ install.bat / start.bat / stop.bat 均实机跑通 |
| 真实学习通课程/作业/题目提取 | ⛔ **未验证**（调试 Edge 未登录，见第五节） |
| AI 分析真实调用 | ⛔ **未验证**（本机无有效 API Key） |

---

## 二、本轮（交付体验）新增与修复

### 新增

| 文件 | 作用 |
|---|---|
| `install.bat` | 检查 Python（跳过 Store 假 python）→ 建 `.venv` → 装依赖 → 自检 |
| `start.bat` | 选择 `.venv` 解释器、检查依赖与端口 → 启动面板并自动开浏览器 |
| `stop.bat` + `scripts/stop_services.ps1` | 按端口停止面板、按命令行清理 MCP 进程，确认端口释放 |
| `scripts/setup_check.py` | 首次配置向导：Python/依赖/Edge/密钥/数据库/端口/profile 七项自检 |
| `.env.example` | 环境变量模板；`.env` 已加入 `.gitignore` |
| `scripts/capture_docs.py` | 自动抓取面板截图供 README 使用 |
| `docs/screenshots/*.png` | README 配图（首页 / 设置 / 日志） |
| `/api/chaoxing/chapters` | 章节解析接口；`parser.parse_chapters` |
| `/api/browser/stop`、`/api/browser/reconnect` | 面板可停止 / 重连浏览器 |
| `main.py setup` | 命令行自检入口；`web` 模式自动开浏览器（`--no-browser` 可关） |

### 修复的真实问题

| # | 问题 | 表现 | 处理 |
|---|---|---|---|
| 1 | **`web/app.py` 语法坏掉** | 我上轮误删函数定义行，`unexpected indent` | 补回 `api_cx_assignments` 定义，加 `compile()` 校验 |
| 2 | **`.bat` 中文导致解析失败** | `'oProfile' is not recognized`、`'ten' is not recognized` | 批处理改为纯 ASCII；中文输出交给 Python |
| 3 | **`.ps1` 中文乱码** | Windows PowerShell 5.1 按 ANSI 读 UTF-8 | 统一保存为 UTF-8 **BOM** |
| 4 | **`wmic` 在 Win11 已移除** | stop.bat 清理 MCP 失败 | 改用 `Get-CimInstance Win32_Process` |
| 5 | **`python` 指向 Microsoft Store 空壳** | install.bat 检测到的版本为空 | 优先复用已有 `.venv`；否则用 `py -3`/真实 python 探测，并给出关闭应用别名的指引 |
| 6 | **CDP 版本检查被系统代理劫持** | 面板显示"CDP 无响应"、版本为"—"，但实际已连接 | `cdp_version()` 显式 `ProxyHandler({})` |
| 7 | **setup_check 中文乱码** | cmd 用 GBK 解码 Python 的 UTF-8 | `sys.stdout.reconfigure(encoding="utf-8")` |

---

## 三、Windows 用户路径（已实机验证）

```
双击 install.bat
  → [ OK ] using existing venv .venv
  → [ OK ] dependencies installed
  → [ OK ] playwright ready (uses local Edge, no browser download)
  → 环境自检 7 项
双击 start.bat
  → [ OK ] 端口空闲 → 启动 → 浏览器自动打开面板
双击 stop.bat
  → [ OK ] 已停止 控制面板：python (PID xxxx)
  → [ OK ] StudyMate 服务已全部停止
```

`install.bat` 输出实测见 `TEST_REPORT.md`。

---

## 四、测试结果（本轮真实输出）

```
pytest tests -q                → 24 passed in 0.31s
compileall                     → exit 0
mcp_smoke.py                   → 7 项全 OK
panel_integration.py           → 8/8 通过
mcp_tools_audit.py             → 10/10 符合预期
setup_check.py                 → 4 OK / 4 WARN（WARN 均为可选配置）
install.bat / start.bat / stop.bat → 全部实机跑通
```

---

## 五、未验证 / 未完成（如实记录）

| 项 | 状态 | 原因 |
|---|---|---|
| 真实课程 / 章节 / 作业列表 | ⛔ 未验证 | 调试 Edge 未登录学习通，课程页 302 到登录页 |
| 真实作业页题目提取 | ⛔ 未验证 | 同上；见 `extraction_report.md` |
| 单选/多选/判断/填空/简答 真实识别率 | ⛔ 未验证 | 需要真实作业页样本 |
| iframe / 富文本 / 图片题 | 部分实现 | iframe 已做深度提取；富文本与图片题未实现 |
| DeepSeek AI 真实调用 | ⛔ 未验证 | 本机未配置有效 API Key（真实调用会返回 401，未伪造成功） |
| 自动作答 / 自动提交 | **不实现** | 代做代考，超出定位 |
| 验证码 / 登录自动化 | **不实现** | 安全红线 |
| 打包 exe | 未做 | 依赖本机 Edge，脚本方式更稳 |

---

## 六、下一步（需要你配合）

1. **登录**：`start.bat` → 面板点「启动调试浏览器」→ 在弹出的 Edge 里登录学习通。
2. 打开一次任意**作业详情页**。
3. 运行：

```bat
.venv\Scripts\python.exe scripts\calibrate.py
```

它会读页面「共 N 题」，与提取数对比，并保存 `data/calibration.html` 供我按真实 DOM 调选择器。

4. **配置 AI**（可选）：`copy .env.example .env` → 填 `DEEPSEEK_API_KEY`。

---

## 七、安全状态

- 仓库与提交内容已扫描：无 `sk-` 真实密钥、无手机号/学号/邮箱、无 Cookie、无 `edge_profile`、无 `settings.json`、无 `.env`。
- `.env` 与 `config/settings.json` 均在 `.gitignore` 中，仓库只保留 `.env.example` 与 `settings.example.json`。
- 面板仅监听 `127.0.0.1`。
