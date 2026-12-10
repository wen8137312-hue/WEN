# StudyMate · 学习通本地浏览器助手

Windows 11 上运行的本地学习辅助工具：连接你**已经登录**的 Edge 浏览器，读取学习通页面（课程 / 作业 / 题目），
把题目交给 AI 做**学习辅助分析**（考点、思路、参考结论、置信度），并提供本地网页控制面板与 MCP 接口。

> 定位：帮你省掉「翻页、找作业、抄题、整理」这些机械劳动，把时间留给真正要动脑的答题。
> **不代替你作答，不代替你提交，不绕过任何验证码或站点权限。**

---

## 一、能做什么

| 能力 | 说明 |
|---|---|
| 连接浏览器 | 通过 CDP（Chrome DevTools Protocol）连接 Edge，复用你手动登录的会话 |
| 读取页面 | 标题、URL、正文、可交互元素（按钮/链接/输入框，含选择器与坐标） |
| 操作页面 | 点击、填表、滚动、跳转、截图 |
| 学习通适配 | 识别页面类型、抓课程列表、抓作业列表（含状态与截止时间）、打开作业详情、提取题目 |
| AI 分析 | 每题输出：考点、解题思路、参考结论、置信度、待核实提醒；低置信度自动标黄 |
| 数据留存 | SQLite 保存课程/作业/题目/分析/日志，题目同时导出 JSON |
| 控制面板 | 七个页签：首页 / 课程 / 作业 / 题目 / AI 分析 / 日志 / 设置 |
| MCP 接口 | 10 个工具，可被其他 AI 助手调用（stdio + JSON-RPC 2.0） |

## 二、环境要求

- Windows 11（Windows 10 亦可）
- Python 3.12+
- Microsoft Edge（已实测 Edge 158）
- 可选：DeepSeek API Key（或任意 OpenAI 兼容端点）

## 三、安装

```bat
install.bat
```

等价于：

```bash
python -m pip install -r requirements.txt
```

> 不需要 `playwright install`：本工具复用你本机的 Edge，不下载 Chromium。

## 四、启动

```bat
start_edge.bat    :: 第 1 步：以调试模式启动 Edge（独立 profile，不影响日常浏览）
start.bat         :: 第 2 步：启动控制面板 http://127.0.0.1:8760
```

首次使用流程：

1. 运行 `start_edge.bat`，会弹出一个**新的 Edge 窗口**（profile 在项目内 `edge_profile/`）。
2. 在这个窗口里**手动登录学习通**（扫码或账号密码）。程序不接触你的账号密码。
3. 回到面板点「连接浏览器」，状态变成「已连接」。
4. 点「识别当前学习通页面」确认状态；未登录会提示你先登录。

## 五、使用流程（学习通）

```
首页 → 抓取课程列表 → 打开某门课 → 抓取作业列表 → 打开某次作业
     → 提取当前页题目 → 交给 AI 分析 → 在「AI 分析」页逐题看思路
     → 你自己在浏览器里作答并提交
```

- 「提取题目」会把结果存到 `data/questions_*.json` 和 SQLite。
- 「交给 AI 分析」需要先配置 API Key（见下节）。
- 置信度低于 60% 或带提醒的题会标为「需复核」。

## 六、配置 AI

三种方式，任选其一：

1. **环境变量（推荐，密钥不落盘）**
   ```bat
   setx DEEPSEEK_API_KEY "sk-xxxx"
   ```
   设置后需重开终端。

2. **面板「设置」页**：填 Base URL / 模型名 / API Key，点保存。
   注意：填了 Key 且没有环境变量时，会写入 `config/settings.json`（明文）。

3. **换其他模型**：Base URL 填任意 OpenAI 兼容地址，例如
   - DeepSeek：`https://api.deepseek.com`，模型 `deepseek-chat`
   - 硅基流动：`https://api.siliconflow.cn`，模型 `deepseek-ai/DeepSeek-V3`
   - 本地 Ollama：`http://127.0.0.1:11434`，模型 `qwen2.5:14b`

## 七、MCP 接口

启动方式：

```bash
python main.py mcp
```

在支持 MCP 的客户端里配置（示例）：

```json
{
  "mcpServers": {
    "studymate": {
      "command": "python",
      "args": ["C:/Users/你的用户名/Desktop/StudyMate/main.py", "mcp"],
      "env": { "DEEPSEEK_API_KEY": "sk-xxxx" }
    }
  }
}
```

### 工具清单

| 工具 | 入参 | 返回 |
|---|---|---|
| `browser_status` | — | Edge 安装/运行、调试端口、连接状态 |
| `browser_get_page` | `max_elements` | 标题、URL、正文、元素列表 |
| `browser_screenshot` | — | `image_base64`（JPEG） |
| `browser_click` | `selector` | 点击结果与当前 URL |
| `browser_scroll` | `dy`, `selector?` | 滚动结果 |
| `chaoxing_get_courses` | — | 课程列表（标题/链接） |
| `chaoxing_get_assignments` | `url?` | 作业列表（标题/状态/截止/链接） |
| `chaoxing_get_assignment_detail` | `href` | 打开作业详情 |
| `chaoxing_extract_questions` | — | 题目列表 + JSON 路径 |
| `ai_analyze_questions` | `context?` | 逐题考点/思路/参考/置信度 |

工具都调用真实实现；未连接浏览器或未配置 Key 时返回 `isError: true` 并带原因，不会假装成功。

## 八、安全与边界

- **不保存账号密码**，登录由你在浏览器里完成。
- **不绕过验证码**、不破解权限、不伪造提交记录。
- **不代填、不代交**：AI 只给学习辅助与参考思路，最终作答与提交由本人完成。
- 所有写操作都有日志，可在「日志」页回看。
- 调试用的 Edge 使用**独立 profile**（`edge_profile/`），不碰你日常浏览器的数据。

## 九、故障排查

| 现象 | 原因 | 处理 |
|---|---|---|
| 连接失败 `ECONNREFUSED 9222` | Edge 没用调试端口启动 | 运行 `start_edge.bat` |
| 状态显示「端口未开放」 | 同上 | 同上 |
| 页面标题/正文是乱码 | 用 PowerShell 直接打印导致 | 面板里查看正常；脚本用 UTF-8 输出 |
| 本地接口 502 | 系统代理把 127.0.0.1 也转发了 | 代理设置里给 `127.0.0.1;localhost` 加例外 |
| 「提取题目」为 0 道 | 页面结构变化或不在作业详情页 | 打开日志页看 `ADAPTER` 调试行；把 HTML 存下来核对 `chaoxing/parser.py` 里的选择器 |
| AI 分析报 401 | Key 无效或未配置 | 设置页填写或用环境变量 |
| AI 分析报 JSON 非法 | 模型输出格式漂移 | 已内置容错；仍失败时降低温度或换模型 |

## 十、目录结构

```
StudyMate/
  main.py                 # 入口：web / edge / mcp
  requirements.txt
  install.bat  start.bat  start_edge.bat
  pytest.ini
  config/settings.py      # 配置读写，密钥优先取环境变量
  browser/
    edge_manager.py       # 检测 / 启动带调试端口的 Edge
    browser_controller.py # CDP 连接、快照、点击、填表、截图
  chaoxing/
    parser.py             # 纯函数解析（可单测）：课程/作业/题目
    adapter.py            # 页面编排：抓取、打开、提取、落盘
  ai/
    model_client.py       # OpenAI 兼容客户端 + JSON 抽取
    answer_analyzer.py    # 提示构造、结果规整、置信度标注
  database/db.py          # SQLite 存储
  web/
    app.py                # FastAPI 接口
    templates/index.html  # 控制面板
    static/{style.css,app.js}
  mcp_server/
    server.py             # stdio JSON-RPC（Windows 兼容）
    tools.py              # 10 个真实工具实现
  scripts/
    check_deps.py  api_smoke.py  mcp_smoke.py
  tests/
    test_parser.py  test_database.py  test_ai.py
```

## 十一、测试

```bash
python -m pytest tests -q          # 18 个单元测试
python scripts/api_smoke.py        # 接口 + 浏览器 + 截图联调（需服务已启动）
python scripts/mcp_smoke.py        # MCP 协议端到端
```

## 十二、已知限制

- 学习通页面结构会变，`chaoxing/parser.py` 里的选择器需要按实际情况维护（已集中在一处并带调试日志）。
- 题目提取对「富文本 + iframe」的作业页可能只抽到部分题目，需要按站点实际结构补规则。
- 只支持 Chromium 内核（Edge/Chrome），不支持 Firefox。
- 不处理验证码、不做登录自动化——这是设计选择。
