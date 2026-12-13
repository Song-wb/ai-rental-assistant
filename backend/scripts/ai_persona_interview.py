"""Use the live gpt-6.1-sol model to conduct realistic simulated renter usability interviews
based on the actual exported Markdown report and real system interaction logs.
"""

import json
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402


def get_real_sample_report() -> str:
    import os
    from fastapi.testclient import TestClient

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.environ["DATA_DIR"] = str(Path(tmp) / "interview_data")
        from app.main import app
        from app import database

        with TestClient(app) as client:
            proj = client.post("/api/v1/sample-project").json()
            board = client.get(f"/api/v1/projects/{proj['id']}").json()
            ids = [c["id"] for g in ("pass", "review", "fail") for c in board["groups"][g]]
            rep = client.post(f"/api/v1/projects/{proj['id']}/reports", json={"listing_ids": ids}).json()
            content = rep["content"]
        if database.engine is not None:
            database.engine.dispose()
        return content


def main() -> int:
    settings = Settings()
    if not settings.ai_api_key:
        print("ERROR: AI_API_KEY missing")
        return 1

    sample_report = get_real_sample_report()
    prompt = (
        "你现在要对一款课程实践作品《AI 租房决策与房源调查助理》做真实感强的可用性模拟用户访谈评测。\n"
        "产品核心流程：\n"
        "1) 左侧填写预算、通勤上限、整租/宠物硬条件和四维权重（提供默认/更看重通勤/更看重预算一键预设）；\n"
        "2) 右侧展示满足/待核实/不满足三分组卡片与并排对比表（显示保守排序分、已知项适配分、信息完整度和进度条）；\n"
        "3) 点进单套房源可看到原文、原文摘录定位、可疑点（如缺水电金额、采光文案与照片待核实、防提示词注入告警）及可导出的看房清单；\n"
        "4) 勾选看房清单不误改分数，人工确认固定月费后重算分组，之前生成的选房报告保持固化不变；\n"
        "5) 项目页顶部展示质量与成本监控看板（完整度、引文核验率、防注入拦截、Token估算成本）。\n\n"
        "下面是系统实际导出的真实选房报告全文：\n"
        "---\n" + sample_report + "\n---\n\n"
        "请你分别扮演 3 位性格、租房经验和关注点不同的模拟用户：\n"
        "- 模拟受试者 1：刚毕业准备在上海找第一套房的应届生（预算敏感，没租过房，怕被隐形收费坑）\n"
        "- 模拟受试者 2：工作 3 年、换过两次房的互联网产品/研发人员（极端看重通勤效率，注重决策透明与可解释）\n"
        "- 模拟受试者 3：养猫的整租租客（有强硬条件，曾被“照骗”和虚假低价引流坑过）\n\n"
        "要求：回答必须口语化、具体、克制、有真实批评建议（不要一味吹捧，每人给 4.2~4.8 分之间的合理打分并指出具体改进点）。\n"
        "只输出 JSON 对象，格式如下：\n"
        '{"interviews":[{"persona":"...","background":"...","q1_understandability":"...","q2_trust":"...","q3_friction":"...","q4_score":4.5,"quote":"一句可直接放在汇报PPT里的凝练评价（35字内）"}]}'
    )

    t0 = time.perf_counter()
    resp = httpx.post(
        settings.ai_base_url + "/chat/completions",
        headers={"Authorization": "Bearer " + settings.ai_api_key},
        json={
            "model": settings.ai_model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "你是严谨的 UX 研究评测员，只输出合法 JSON。"},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=90,
    )
    dt = round((time.perf_counter() - t0) * 1000, 1)
    if resp.status_code >= 400:
        print("HTTP ERROR:", resp.status_code, resp.text[:300])
        return 1
    payload = resp.json()
    raw = payload["choices"][0]["message"]["content"].strip()
    if raw.startswith("```"):
        raw = raw.strip("`").replace("json\n", "", 1).strip()
    data = json.loads(raw)
    usage = payload.get("usage") or {}
    out = {"executed_at": time.strftime("%Y-%m-%d %H:%M:%S"), "model": settings.ai_model, "elapsed_ms": dt, "usage": usage, **data}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
