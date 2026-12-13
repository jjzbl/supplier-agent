from fastapi import HTTPException
import logging
import graph
from graph import run_supplier
from scoring import ScopeJudgment


def fake_retrieve(question, collection, k=3):
    return {"ids": [["第十七条", "第十九条", "第二十五条", "第二十七条"]],
            "documents": [["第十七条 ……", "第十九条 ……", "第二十五条 ……", "第二十七条 ……"]]}


# ===== 测试 1：大模型调用失败 → fallback =====
def test_llm_failure_goes_to_fallback(monkeypatch):
    def fake_judge(business_scope, rules, name):
        raise HTTPException(status_code=503, detail="假装大模型挂了")

    monkeypatch.setattr(graph, "judge_scope", fake_judge)
    monkeypatch.setattr(graph, "retrieve", fake_retrieve)

    result = run_supplier({
        "name": "测试公司", "years_established": 2,
        "registered_capital": 200, "business_scope": "服装原料批发",
    })

    assert result['total_score'] == result['rule_score']
    assert result['llm_success'] is False
    assert result['relevance'] == "大模型调用失败"
    assert result['cited_rules'] == []
    assert result["llm_score"] == 0
    assert "大模型调用失败，经营范围按 0 分处理" in result["reasons"][-1]


# ===== 测试 2：无关 → 一票否决 =====
def test_irrelevant_is_vetoed(monkeypatch):
    def fake_judge(business_scope, rules, name):
        return ScopeJudgment(relevance="无关", reason="奶茶店，与化工无关", cited_rules=["第二十五条"])

    monkeypatch.setattr(graph, "judge_scope", fake_judge)
    monkeypatch.setattr(graph, "retrieve", fake_retrieve)

    result = run_supplier({
        "name": "测试奶茶店", "years_established": 10,
        "registered_capital": 5000, "business_scope": "奶茶饮品制作与销售",
    })

    assert result["risk_level"] == "不予准入"
    assert result.get("total_score") == None      
    assert result["reasons"][-1] == "经营范围与本公司主营无关，触发第二十五条，一票否决"   # ← 这行要改


# ===== 测试 3：无法判断 → 0 分 + 转人工 =====
def test_undeterminable_goes_to_review(monkeypatch, caplog):
    def fake_judge(business_scope, rules, name):
        return ScopeJudgment(relevance="无法判断", reason="经营范围为空", cited_rules=["第二十七条"])

    monkeypatch.setattr(graph, "judge_scope", fake_judge)
    monkeypatch.setattr(graph, "retrieve", fake_retrieve)

    with caplog.at_level(logging.INFO):
        result = run_supplier({
            "name": "测试空范围公司", "years_established": 6,
            "registered_capital": 2000, "business_scope": "",
        })

    assert result["relevance"] == "无法判断"
    assert result["llm_score"] == 0
    assert "需要人工复核" in caplog.text