"""题目分析：把题目交给模型，拿到「考点 / 思路 / 参考建议 / 置信度」。

定位是学习辅助：给出推导与依据，标注不确定项，最终作答与提交由使用者本人完成。
"""
from __future__ import annotations

import json
from typing import Any

from ai.model_client import AIError, ModelClient, extract_json

SYSTEM_PROMPT = """你是一名严谨的学科辅导老师，正在帮助学生理解一份练习/作业中的题目。

要求：
1. 逐题分析，不要跳题；题干为空或无法辨认时，明确写“题干缺失”。
2. 对每道题给出：考查知识点（topic）、解题思路（reasoning）、参考结论（suggestion）、置信度（0~1）。
3. 参考结论用于学生自查，不确定时必须降低 confidence 并在 note 里说明不确定的原因。
4. 不允许编造教材页码、不存在的定理；没有把握就写“需要查证”。
5. 只输出 JSON 数组，不要输出解释性文字。数组每一项字段：
   {"index": 题号, "topic": "考点", "reasoning": "解题思路，分步写", "suggestion": "参考结论/参考草稿",
    "confidence": 0.0~1.0, "note": "不确定点或提醒"}
"""


def build_messages(questions: list[dict], context: str = "") -> list[dict[str, str]]:
    lines = []
    for q in questions:
        opts = "；".join(f"{o.get('key')}. {o.get('text')}" for o in q.get("options", [])) or "（无选项）"
        lines.append(f"题号 {q.get('index')}｜题型 {q.get('type')}\n题干：{q.get('stem')}\n选项：{opts}")
    user = "以下是需要分析的题目：\n\n" + "\n\n".join(lines)
    if context:
        user += f"\n\n补充课程/作业信息：{context}"
    user += "\n\n请按系统要求输出 JSON 数组。"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def normalize(items: Any, questions: list[dict]) -> list[dict]:
    """把模型输出规整成固定结构，缺失字段补默认值。"""
    if isinstance(items, dict):
        items = items.get("items") or items.get("results") or [items]
    if not isinstance(items, list):
        items = []
    by_index = {q.get("index"): q for q in questions}
    out: list[dict] = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        idx = it.get("index", i + 1)
        try:
            idx = int(idx)
        except Exception:
            idx = i + 1
        q = by_index.get(idx, {})
        try:
            conf = float(it.get("confidence", 0.0))
        except Exception:
            conf = 0.0
        conf = max(0.0, min(1.0, conf))
        out.append({
            "index": idx,
            "type": q.get("type", ""),
            "stem": q.get("stem", ""),
            "topic": str(it.get("topic", "") or ""),
            "reasoning": str(it.get("reasoning", "") or ""),
            "suggestion": str(it.get("suggestion", "") or ""),
            "confidence": conf,
            "note": str(it.get("note", "") or ""),
            "needs_check": conf < 0.6 or bool(it.get("note")),
        })
    # 模型漏答的题补空
    covered = {x["index"] for x in out}
    for q in questions:
        if q.get("index") not in covered:
            out.append({
                "index": q.get("index"), "type": q.get("type", ""), "stem": q.get("stem", ""),
                "topic": "", "reasoning": "", "suggestion": "", "confidence": 0.0,
                "note": "模型未返回该题，请人工分析", "needs_check": True,
            })
    out.sort(key=lambda x: x["index"])
    return out


VERIFY_PROMPT = """你是一名严格的审题老师，正在复核另一位老师给出的参考结论。

对每道题：
1. 检查原结论是否有事实/逻辑错误；
2. 若错误，给出更正后的结论并说明错在哪；
3. 若无法确认，写“无法确认”，不要臆测。

只输出 JSON 数组，每项字段：
{"index": 题号, "verdict": "ok|wrong|unsure", "corrected": "更正后的参考结论或空", "reason": "依据"}
"""


def build_verify_messages(items: list[dict]) -> list[dict[str, str]]:
    lines = []
    for it in items:
        lines.append(
            f"题号 {it['index']}｜题型 {it.get('type', '')}\n题干：{it.get('stem', '')}\n"
            f"原结论：{it.get('suggestion', '')}\n原思路：{it.get('reasoning', '')}"
        )
    user = "请复核以下题目的参考结论：\n\n" + "\n\n".join(lines) + "\n\n请按要求输出 JSON 数组。"
    return [{"role": "system", "content": VERIFY_PROMPT}, {"role": "user", "content": user}]


class AnswerAnalyzer:
    def __init__(self, client: ModelClient) -> None:
        self.client = client

    async def analyze(self, questions: list[dict], context: str = "", verify: bool = True) -> dict:
        if not questions:
            raise AIError("没有可分析的题目：请先提取题目")
        msgs = build_messages(questions, context)
        raw = await self.client.chat(msgs)
        try:
            parsed = extract_json(raw)
        except Exception as e:
            raise AIError(f"模型输出不是合法 JSON：{e}") from e
        items = normalize(parsed, questions)

        # 二次核对：只把低置信度/带提醒的题再问一遍，省 token
        verify_info = {"checked": 0, "corrected": 0, "skipped": True}
        if verify:
            todo = [x for x in items if x["needs_check"]][:8]
            if todo:
                verify_info = await self.verify(todo, items)

        low = [x for x in items if x["needs_check"]]
        return {
            "model": self.client.model,
            "count": len(items),
            "items": items,
            "uncertain": len(low),
            "verify": verify_info,
            "disclaimer": "以上为学习辅助内容，可能存在错误，请自行核对教材与老师要求后再作答；提交由本人完成。",
            "raw_len": len(raw),
        }

    async def verify(self, todo: list[dict], items: list[dict]) -> dict:
        """对不确定项做二次核对，把结论回写到 items。"""
        info = {"checked": 0, "corrected": 0, "skipped": False, "errors": []}
        try:
            raw = await self.client.chat(build_verify_messages(todo), temperature=0.0)
            data = extract_json(raw)
        except Exception as e:
            info["errors"].append(str(e)[:200])
            info["skipped"] = True
            return info
        if isinstance(data, dict):
            data = data.get("items") or []
        by_idx = {it["index"]: it for it in items}
        for rec in data if isinstance(data, list) else []:
            if not isinstance(rec, dict):
                continue
            idx = rec.get("index")
            target = by_idx.get(idx)
            if not target:
                continue
            info["checked"] += 1
            verdict = str(rec.get("verdict", "")).lower()
            reason = str(rec.get("reason", "") or "")
            corrected = str(rec.get("corrected", "") or "")
            if verdict == "wrong" and corrected:
                target["verify_note"] = f"二次核对：原结论有误 → {corrected}（依据：{reason}）"
                target["suggestion"] = corrected
                target["confidence"] = min(target.get("confidence", 0.4), 0.5)
                target["needs_check"] = True
                info["corrected"] += 1
            elif verdict == "ok":
                target["verify_note"] = f"二次核对：结论一致（{reason or '无补充'}）"
                target["confidence"] = max(target.get("confidence", 0.6), 0.75)
                target["needs_check"] = bool(target.get("note"))
                info["corrected"] += 0
            else:
                target["verify_note"] = f"二次核对：无法确认（{reason or '模型未给出依据'}）"
                target["needs_check"] = True
        return info
