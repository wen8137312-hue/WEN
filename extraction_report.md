# extraction_report · 真实学习通题目提取

状态：**⛔ BLOCKED（等待本人登录）**
最后更新：2026-12-10
执行人：StudyMate 自动诊断脚本 `scripts/diag_real.py` / `scripts/calibrate.py`

---

## 一、当前阻塞原因（有证据）

打开调试 Edge（独立 profile，`edge_profile/`）后访问课程页：

```
请求：https://mooc1.chaoxing.com/visit/interaction
结果：302 → https://passport2.chaoxing.com/login?refer=...&fid=0&newversion=true
页面标题：用户登录
判定：need_login = true，page_kind = login
```

因此：**没有登录态 → 进不了课程页 → 进不了作业页 → 没有真实题目可提取。**

按项目规则，登录由你本人在弹出的 Edge 窗口完成，程序不接触账号密码、不做登录自动化、不绕过验证。

---

## 二、本轮已在真实页面上验证的内容

| 项目 | 结果 |
|---|---|
| 连接真实 Edge（158.0.4370.61） | ✅ CDP 9222 连接成功 |
| 读取真实页面标题/URL | ✅ `超星慕课` / `https://mooc1.chaoxing.com/` |
| 读取真实 DOM 元素 | ✅ 19 个可见可交互元素，选择器可用 |
| 截取真实页面 | ✅ 170 KB JPEG |
| 登录态识别 | ✅ 正确判定未登录并给出提示 |
| 登录页题目误判 | ✅ 已修复：原先误报 2 道「题目」，现为 0 |

---

## 三、真实提取结果（尚无可填数据）

| 指标 | 数值 |
|---|---|
| 实际识别题目数量 | — （需登录后作业页） |
| 单选 / 多选 / 判断 / 填空 / 简答 | — |
| 提取失败题目 | — |
| iframe 数量与内容 | — |
| 图片题数量 | — |
| 页面显示“共 N 题” vs 提取数 | — |
| 解析错误 | — |

**这些数值刻意留空，而不是填 0 或编造。**

---

## 四、登录后我会执行的步骤（可复现）

```bat
:: 1. 启动调试浏览器（已在运行可跳过）
start_edge.bat

:: 2. 你在弹出的 Edge 窗口里扫码/账号登录学习通，然后打开一次作业详情页

:: 3. 我运行校准
python scripts/calibrate.py
```

`calibrate.py` 会：

1. 读当前页类型与登录态（登录页直接返回码 2，不继续）；
2. 调 `extract_questions(deep=True)`：主文档 + 全部 iframe 合并去重；
3. 用 `count_hint()` 正则读页面「共 N 题」作为对照；
4. 输出：页面题数、提取题数、差值、前 5 题样例；
5. 保存 `data/calibration.html`（真实 DOM，用于改选择器）与 `data/questions_last.json`；
6. 退出码：一致为 0，不一致为 1。

---

## 五、预期需要调整的地方（基于学习通常见结构）

| 结构 | 可能的问题 | 调整方向 |
|---|---|---|
| 题目容器 | class 可能不是 `question/TiMu`，而是 `TiMuDiv`、`topic-item` | 在 `chaoxing/parser.py` 的容器关键词里追加 |
| iframe | `iframe#iframe` 承载 `mooc-ans` 答题页 | `deep=True` 已覆盖；若跨域受限会记录在 `sources` |
| 选项 | 可能是 `li` 内 `A.` 与 `<input>` 混排 | 现有 `INLINE_OPTION_RE` 覆盖，需真实样本确认 |
| 图片题 | 题干含 `<img>`，文字为空 | 需要新增：提取 `img[src]` 并写入 `stem_images` |
| 富文本 | UEditor 富文本框 | 只读正文可解析，编辑区内容需单独取值 |
| 懒加载 | 长列表滚动后才渲染 | `wait_ready()` + `browser_scroll` 已在流程里 |

---

## 六、给用户的提示

> 你只需要做一件事：在弹出的那个 Edge 窗口里登录学习通，并打开一次任意作业详情页，然后告诉我“好了”。
> 我会立刻跑校准，用真实 DOM 把选择器调对，并把上表的空格填满。
