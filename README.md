# StudyMate · 学习通本地学习助手

Windows 11 上运行的**本地**学习通（chaoxing.com）学习辅助工具。

连接你自己已登录的 Edge 浏览器，读取课程 / 章节 / 作业 / 题目，把题目交给 AI 输出**考点、解题思路、参考结论、置信度**，
并提供中文网页面板与 MCP 接口，方便其他 AI 助手调用。

> **定位**：省掉翻页、找作业、抄题、整理这些机械劳动，把时间留给真正要动脑的答题。
> **不代替你作答，不代替你提交，不绕过验证码，不保存账号密码。**

---

## 一、界面预览

**首页**：连接状态 + 当前页面实时截图 + 快捷操作

![首页](docs/screenshots/panel_home.png)

**设置页**：模型地址、密钥、调试端口、启动页

![设置](docs/screenshots/panel_settings.png)

**日志页**：所有操作留痕，含适配器调试信息

![日志](docs/screenshots/panel_logs.png)

---

## 二、能做什么

| 能力 | 说明 |
|---|---|
| 连接浏览器 | 通过 CDP 连接 Edge，复用你**手动登录**的会话 |
| 读取页面 | 标题、URL、正文、可点击元素（含选择器与坐标） |
| 操作页面 | 点击、填表、滚动、跳转、截图、停止/重连 |
| 学习通解析 | 课程列表、章节、作业列表（状态+截止时间）、作业详情 |
| 题目提取 | 单选/多选/判断/填空/简答，支持 iframe，自动与"共 N 题"对比 |
| AI 分析 | 考点、思路、参考结论、置信度、二次核对、低置信度标黄 |
| 数据留存 | SQLite 保存全部结果；题目可导出 JSON |
| MCP 接口 | 10 个工具，可被其他 AI 助手调用 |

---

## 三、安装（三分钟）

### 方式 A：双击安装（推荐）

```text
1) 解压项目到任意目录（路径不要含空格更好）
2) 双击 install.bat
3) 看到 "install finished" 即完成
```

`install.bat` 会依次做：

1. 检查 Python（3.10+，会自动跳过 Microsoft Store 的假 python）
2. 创建虚拟环境 `.venv`
3. 安装依赖 `requirements.txt`
4. 检查 Playwright（**不需要下载 Chromium**，本项目只连接你本机 Edge）
5. 运行环境自检 `scripts/setup_check.py`

### 方式 B：手动安装

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\setup_check.py --fix-db
```

### 安装要求

- Windows 10 / 11
- Microsoft Edge（系统自带）
- Python 3.10 及以上；若 `python` 命令指向 Microsoft Store 的空壳，请到 python.org 安装并勾选 **Add python.exe to PATH**

---

## 四、首次使用（重要）

### 第 1 步：启动

双击 **start.bat**。它会：
- 使用 `.venv` 里的 Python
- 启动面板 `http://127.0.0.1:8760`
- **自动打开浏览器**到面板页

### 第 2 步：启动调试浏览器并登录

在面板点 **「启动调试浏览器」**，会弹出一个**独立的 Edge 窗口**（profile 在项目内 `edge_profile/`，不影响你日常浏览）。

在这个窗口里**手动登录学习通**（扫码或账号密码）。程序不接触你的账号密码。

> 首次需要登录，之后 profile 会保留登录态，除非你清除。

### 第 3 步：连接并读取

1. 面板点 **「连接浏览器」** → 状态变绿色「已连接」
2. 点 **「识别当前学习通页面」** 确认页面类型
3. 点 **「抓取课程列表」** → 切到「课程」页查看
4. 打开某门课的作业列表 → 点 **「抓取作业列表」**
5. 点开一次作业详情 → 点 **「提取当前页题目」**

### 第 4 步（可选）：配置 AI

三种方式任选：

**方式一：`.env` 文件（推荐）**

```bat
copy .env.example .env
notepad .env
:: 写入 DEEPSEEK_API_KEY=sk-你的密钥
```

`.env` 已被 `.gitignore` 排除，不会提交到 Git。

**方式二：系统环境变量**

```bat
setx DEEPSEEK_API_KEY "sk-你的密钥"
```

**方式三：面板「设置」页**直接填写（会明文存到 `config/settings.json`，不推荐）

配置好后在「题目」页点 **「交给 AI 分析」**。

### 第 5 步：停止

双击 **stop.bat**，会安全停止面板与残留的 MCP 进程（不会关闭你的 Edge 窗口）。

---

## 五、双模式（核心）

![双模式入口](docs/screenshots/panel_home_modes.png)

### 模式 A：正式作业辅助（默认）

适用学习通等**计分作业**。流程：读取题目 → AI 逐题分析 → 二次核验 → 你审核 → 复制答案 / 页面定位。
**不自动填写、不自动提交**，最终作答与提交由你本人完成。

### 模式 B：练习题全自动

适用**你自己准备的练习题**（本机练习页、或你加入白名单的域名）。流程：自动填写 → 自动核对 → 自动评分 → 整理错题。

> **硬性限制**：`practice/guard.py` 在代码层面拦截 `chaoxing.com` 及其所有子域，
> 即使把它写进白名单也会被拒绝。试图在学习通页面上执行自动填写会返回 **403**（已实测）。

打开方式：启动面板 → 首页「练习题全自动」卡片 → 点「打开本地练习页」试用。

![练习页](docs/screenshots/practice_page.png)

自定义白名单：在 `config/settings.json` 里加

```json
"practice_allowlist": ["practice.example.com"]
```

---

## 六、使用流程（一图流）

```text
start.bat
   ↓ 自动打开面板
启动调试浏览器 → 手动登录学习通 → 连接浏览器
   ↓
识别页面 → 抓课程 → 抓作业 → 打开作业详情
   ↓
提取题目（自动对比“共 N 题”）
   ↓
【一键处理作业】逐题分析 → 二次复核 → 格式自检 → 你审核
   ↓
复制答案 → 你自己粘贴到学习通 → 你检查并提交
```

---

## 七、一键处理作业

![一键处理](docs/screenshots/panel_task.png)

点击「一键处理作业」后，任务引擎会：

1. **逐题分析**：每道题单独调用 AI，失败自动重试 2 次，单题失败不影响其他题；
2. **二次复核**：对低置信度题用独立提示词再问一遍，结论冲突时标记「需人工确认」，不擅自选择；
3. **格式自检**：不依赖 AI 的确定性校验——单选是否只选一个、多选是否至少两个、判断是否可判定、填空数量是否匹配、简答是否过短；
4. **进度可视化**：进度条 + 当前阶段 + 已完成/失败计数；
5. **可暂停/继续/取消**：每完成一题即落库，进程重启后点「继续」可断点续跑；
6. **答案审核**：每题可改答案、确认、复制、重新分析；「全部确认」批量操作；「自检全部」汇总问题。

> **关于「辅助填写」**：本工具**不会**把答案自动填进学习通页面、也不会点提交。
> 原因：那等于 AI 替你完成一份计分作业。每个答案框右上角有「复制答案」按钮，
> 你粘贴一次即可——保留人工这一步，作业才是你的。

任务与题目明细全部写入 SQLite（`jobs` / `job_items` 两张表），关掉软件也不丢。

---

## 八、答案总表与导出

![任务与总表](docs/screenshots/panel_task.png)

任务完成后，「一键处理」页的「答案总表」可以：

| 操作 | 说明 |
|---|---|
| 生成总表 | 页内预览极简清单：`第 1 题：B` / `第 2 题：A、C` |
| 导出 TXT | 纯文本清单，适合粘贴到记事本 |
| 导出 Markdown | **详细版**：题目、选项、答案、解析、核验依据、置信度、是否需人工确认 |
| 导出 CSV | 表格版，可用 Excel 打开做二次统计 |

文件通过浏览器直接下载（`answers.txt` / `answers.md` / `answers.csv`）。

### 一键处理整份作业

首页「快捷操作」里的**一键处理整份作业**按钮，会在当前打开的作业页上依次执行：

1. 打开并读取作业页面（`domcontentloaded` + 网络空闲等待）
2. 提取全部题目（含 iframe）
3. 保存原始题目到 JSON 与 SQLite
4. 分批调用 AI 逐题分析
5. 第二轮独立核验
6. 整理结果并进入待审核

全程**不填写、不提交**；进度、暂停、恢复、断点续处理都在「一键处理」页可见。

### 课程资料分类与引用

资料库支持按课程归档：导入时填写课程名，检索时**同课程资料加权 1.5 倍**，
上下文里会带上 `[文件名 · 课程名]`，AI 输出解析时会写明依据来源；没有命中资料时不会编造引用。
## 九、MCP 接口（给其他 AI 助手用）

启动：

```bash
.venv\Scripts\python.exe main.py mcp
```

客户端配置示例：

```json
{
  "mcpServers": {
    "studymate": {
      "command": "C:/Users/你的用户名/Desktop/StudyMate/.venv/Scripts/python.exe",
      "args": ["C:/Users/你的用户名/Desktop/StudyMate/main.py", "mcp"],
      "env": { "DEEPSEEK_API_KEY": "sk-xxxx" }
    }
  }
}
```

### 工具清单

| 工具 | 入参 | 返回 |
|---|---|---|
| `browser_status` | — | Edge 状态、CDP 端口、连接状态、标签页 |
| `browser_get_page` | `max_elements`, `wait` | 标题、URL、正文、元素列表 |
| `browser_screenshot` | — | `image_base64`（JPEG） |
| `browser_click` | `selector`, `timeout_ms` | 点击结果；选择器不存在则报错 |
| `browser_scroll` | `dy`, `selector?` | 滚动结果 |
| `chaoxing_get_courses` | — | 课程列表（未登录时返回 `need_login`） |
| `chaoxing_get_assignments` | `url?` | 作业列表（标题/状态/截止/链接） |
| `chaoxing_get_assignment_detail` | `href` | 打开作业详情 |
| `chaoxing_extract_questions` | — | 题目列表、`expected`/`match` 对比、JSON 路径 |
| `ai_analyze_questions` | `context?` | 逐题考点/思路/参考/置信度 |

所有工具返回统一结构：`{"ok": true, "tool": "...", "data": {...}}` 或 `{"ok": false, "error": {...}}`。

---

## 十、故障排除

| 现象 | 原因 | 处理 |
|---|---|---|
| `install.bat` 报 no usable Python | `python` 是 Microsoft Store 空壳 | 装 python.org 版本并勾选 Add to PATH；或关闭应用执行别名 |
| 连接失败 `ECONNREFUSED 9222` | Edge 不是调试模式启动 | 点「启动调试浏览器」或运行 `start_edge.bat` |
| 面板显示"端口已开但 CDP 无响应" | 系统代理把 127.0.0.1 也转发了 | 代理软件里给 `127.0.0.1;localhost` 加例外 |
| 面板打不开 | 端口被占用 | 运行 `stop.bat` 后重开；或 `start.bat` 会提示并直接打开 |
| 「提取题目」为 0 道 | 不在作业详情页 / 未登录 / DOM 变化 | 看「日志」页的 `ADAPTER` 行；用 `python scripts/calibrate.py` 校准 |
| AI 分析报 401 | 密钥无效 | 检查 `.env` 或设置页 |
| AI 分析报 JSON 非法 | 模型输出格式漂移 | 降低温度；已内置容错与二次核对 |
| 中文乱码 | 控制台编码 | 面板不受影响；命令行请确认 `chcp 65001` |

---

## 十一、目录结构

```
StudyMate/
├── install.bat / start.bat / stop.bat   一键安装 / 启动 / 停止
├── main.py                              setup | web | edge | mcp
├── requirements.txt
├── .env.example                         环境变量模板（复制为 .env）
├── config/settings.py                   配置读写（.env + settings.json + 环境变量）
├── browser/                             Edge 检测、CDP 控制、快照
├── chaoxing/                            页面解析（课程/章节/作业/题目）
├── ai/                                  OpenAI 兼容客户端、分析、二次核对
├── database/db.py                       SQLite
├── mcp_server/                          MCP Server + 10 个工具
├── web/                                 FastAPI + 控制面板
├── scripts/                             自检、诊断、校准、测试脚本
├── tests/                               24 个单元测试
└── docs/screenshots/                    README 用截图
```

---

## 十二、安全说明

- 不保存账号密码；登录由你在浏览器里完成。
- 不绕过验证码、不破解权限、不伪造提交。
- 不自动作答、不自动提交。
- 密钥只放 `.env` 或环境变量；`.env` 已在 `.gitignore` 中。
- 调试 Edge 使用独立 profile，不动你日常浏览器数据。
- 面板只监听 `127.0.0.1`，不对局域网暴露。

---

## 十三、测试

```bat
.venv\Scripts\python.exe -m pytest tests -q          :: 24 passed
.venv\Scripts\python.exe scripts\setup_check.py      :: 环境自检
.venv\Scripts\python.exe scripts\mcp_smoke.py        :: MCP 协议端到端
.venv\Scripts\python.exe scripts\mcp_tools_audit.py  :: 10 工具审计
.venv\Scripts\python.exe scripts\panel_integration.py:: 面板 8 接口（需面板已启动）
```

真实学习通题目提取需要你本人登录后运行：

```bat
.venv\Scripts\python.exe scripts\calibrate.py
```
