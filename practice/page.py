"""本地练习页生成：用于模式 B 的真实端到端测试。

页面自带 5 种题型、答案键和读取作答的 JS 接口（window.__readAnswers()）。
这是一个真实可交互的页面，不是给测试伪造结果的桩。
"""
from __future__ import annotations

import json

QUESTIONS = [
    {"id": 1, "type": "单选题", "stem": "1 + 1 等于几？", "options": ["A. 1", "B. 2", "C. 3", "D. 4"], "answer": "B"},
    {"id": 2, "type": "多选题", "stem": "下列哪些是偶数？", "options": ["A. 2", "B. 3", "C. 4", "D. 5"], "answer": "AC"},
    {"id": 3, "type": "判断题", "stem": "地球是圆的。", "options": ["正确", "错误"], "answer": "正确"},
    {"id": 4, "type": "填空题", "stem": "光在真空中的速度约为 ____ 万公里/秒。", "options": [], "answer": "30"},
    {"id": 5, "type": "简答题", "stem": "简述进程与线程的区别。", "options": [],
     "answer": "进程是资源分配的基本单位，线程是CPU调度的基本单位；同一进程内的线程共享地址空间。"},
]


def build_page() -> str:
    key = {str(q["id"]): q["answer"] for q in QUESTIONS}
    blocks = []
    for q in QUESTIONS:
        qid = q["id"]
        if q["type"] in ("单选题", "多选题"):
            kind = "radio" if q["type"] == "单选题" else "checkbox"
            opts = "".join(
                f'<label class="opt"><input type="{kind}" name="q{qid}" value="{o[0]}" '
                f'data-q="{qid}"> {o}</label>' for o in q["options"]
            )
            body = f'<div class="options">{opts}</div>'
        elif q["type"] == "判断题":
            opts = "".join(
                f'<label class="opt"><input type="radio" name="q{qid}" value="{o}" data-q="{qid}"> {o}</label>'
                for o in q["options"]
            )
            body = f'<div class="options">{opts}</div>'
        elif q["type"] == "填空题":
            body = f'<input type="text" class="blank" data-q="{qid}" placeholder="填写答案">'
        else:
            body = f'<textarea class="short" data-q="{qid}" placeholder="填写答案"></textarea>'
        blocks.append(f'''
  <div class="q" data-qid="{qid}">
    <div class="stem"><span class="badge">{q["type"]}</span>第 {qid} 题：{q["stem"]}</div>
    {body}
  </div>''')

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>StudyMate 本地练习页</title>
<style>
  body {{ background:#0f1115; color:#e6e9ef; font-family:"Microsoft YaHei",system-ui,sans-serif; padding:28px; }}
  .wrap {{ max-width: 820px; margin: 0 auto; }}
  h1 {{ font-size: 20px; }}
  .note {{ color:#8b94a3; font-size:13px; margin-bottom:18px; }}
  .q {{ background:#161a21; border:1px solid #262d38; border-radius:10px; padding:16px; margin-bottom:14px; }}
  .stem {{ font-size:14px; margin-bottom:10px; }}
  .badge {{ background:#2a3140; color:#8ab4ff; padding:2px 8px; border-radius:999px; font-size:12px; margin-right:8px; }}
  .options {{ display:flex; flex-wrap:wrap; gap:14px; }}
  .opt {{ cursor:pointer; font-size:13.5px; }}
  input[type=text], textarea {{ width:100%; background:#12161d; color:#e6e9ef; border:1px solid #262d38;
    border-radius:8px; padding:8px 10px; font-size:13px; font-family:inherit; }}
  textarea {{ min-height:70px; }}
  .bar {{ display:flex; gap:10px; margin-top:18px; }}
  button {{ background:#4f8cff; color:#fff; border:0; border-radius:8px; padding:9px 16px; cursor:pointer; }}
  button.ghost {{ background:#1c212a; border:1px solid #262d38; color:#e6e9ef; }}
  #result {{ margin-top:16px; font-size:14px; white-space:pre-wrap; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>StudyMate 本地练习页</h1>
  <div class="note">这是 StudyMate 自带的练习题页面，用于验证「练习题全自动」模式。答案不会影响任何成绩。</div>
{''.join(blocks)}
  <div class="bar">
    <button class="ghost" onclick="__readAnswers() && alert(JSON.stringify(window.__readAnswers(), null, 2))">读取我的作答</button>
    <button class="ghost" onclick="__grade()">自评一次</button>
  </div>
  <div id="result"></div>
</div>
<script>
const KEY = {json.dumps(key, ensure_ascii=False)};

window.__meta = {{ title: document.title, questions: {len(QUESTIONS)}, mode: "practice" }};

window.__readAnswers = function () {{
  const out = {{}};
  document.querySelectorAll('.q').forEach(block => {{
    const qid = block.dataset.qid;
    const radios = block.querySelectorAll('input[type=radio]:checked');
    const boxes = block.querySelectorAll('input[type=checkbox]:checked');
    const blank = block.querySelector('input[type=text]');
    const short = block.querySelector('textarea');
    if (radios.length) out[qid] = radios[0].value;
    else if (boxes.length) out[qid] = Array.from(boxes).map(b => b.value).sort().join('');
    else if (blank) out[qid] = blank.value.trim();
    else if (short) out[qid] = short.value.trim();
    else out[qid] = '';
  }});
  return out;
}};

window.__grade = function () {{
  const mine = window.__readAnswers();
  let right = 0, total = 0, detail = [];
  Object.keys(KEY).forEach(k => {{
    total++;
    const ok = (mine[k] || '').replace(/\\s/g, '') === KEY[k].replace(/\\s/g, '');
    if (ok) right++;
    detail.push(`第${{k}}题：${{ok ? '正确' : '错误（应为 ' + KEY[k] + '）'}}`);
  }});
  const text = `得分：${{right}}/${{total}}\\n` + detail.join('\\n');
  document.getElementById('result').textContent = text;
  return {{ right, total, detail }};
}};
</script>
</body>
</html>
"""
