from typing import TypedDict, Annotated
import operator, uuid
from scoring import get_risk_level, judge_scope
from fastapi import HTTPException
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver    
from rag import retrieve, collection
import logging

logger = logging.getLogger(__name__)

class SupplierState(TypedDict):
    name: str                   # 公司名称
    years_established: int      # 成立年限
    registered_capital: float   # 注册资本（万元）
    business_scope: str         # 经营范围
    rule_score: int             # 分数1
    llm_score: int              # 分数2
    llm_success: bool           # llm是否成功
    total_score: int            # 总分
    risk_level: str             #风险等级
    reasons: Annotated[list[str], operator.add]
    retrieved_rules: list[str]
    retrieved_ids: list[str]
    relevance:str
    cited_rules:list[str]

#节点函数
def rule_score_node(state: SupplierState) -> dict:
    years_established = state["years_established"]
    registered_capital = state["registered_capital"]
    score = 0
    reasons = []
    if years_established >= 5:
        score += 40
        reasons.append("成立满 5 年，经营相对稳定（+40）")
    
    elif years_established >= 2:
        score += 25
        reasons.append("成立2-5年,需关注经营稳定性（+25）")
    
    else:
        score += 10
        reasons.append("成立不足2年（+10）")

    if registered_capital >= 1000:
        score += 30
        reasons.append("注册资本较高（+30）")
    
    elif registered_capital >= 100:
        score += 20
        reasons.append("注册资本一般（+20）")
    
    else:
        score += 5
        reasons.append("注册资本偏低（+5）")
    return {"rule_score": score,"reasons":reasons}

def llm_score_node(state: SupplierState) -> dict:
    try:
        judgment = judge_scope(state["business_scope"],state["retrieved_rules"],state["name"])
        judgment_score = {"高度相关": 30, "部分相关": 15, "无关": 0, "无法判断": 0}[judgment.relevance]
        rules_text = "、".join(judgment.cited_rules)
        reasons =[]
        reasons.append(f"经营范围{judgment.relevance}（+{judgment_score}）：{judgment.reason} \n依据：{rules_text}")
        for i in judgment.cited_rules:
            if i not in state["retrieved_ids"]:
                reasons.append(f"⚠ {i}不在检索结果中，可能是大模型编造的")
        return {"llm_score": judgment_score, "llm_success": True, 
                "reasons": reasons,"relevance":judgment.relevance,
                "cited_rules":judgment.cited_rules }
    except HTTPException:
        return {"llm_success":False, "relevance": "大模型调用失败", "cited_rules": []}

def fallback_node(state: SupplierState) -> dict:
    return {"llm_score": 0,"reasons":["大模型调用失败，经营范围按 0 分处理"]}

def aggregate_node(state: SupplierState) -> dict:
    total_score = state["llm_score"] +state["rule_score"]

    risk_level = get_risk_level(total_score)
    
    return {"total_score": total_score, "risk_level": risk_level}

def human_review_node(state: SupplierState) -> dict:
    logger.info(f"{state["name"]}需要人工复核")
    return {}

def retrieve_rules_node(state: SupplierState) ->dict:
    result = retrieve(f"经营范围：{state['business_scope']}", collection,k=3)
    retrieved_ids = result["ids"][0]
    retrieved_rules = result["documents"][0]
    return {"retrieved_ids": retrieved_ids, "retrieved_rules": retrieved_rules}
        
def veto_node(state: SupplierState) ->dict:
    return {"risk_level": "不予准入", "reasons": ["经营范围与本公司主营无关，触发第二十五条，一票否决"]}

#路由函数

def route_after_llm(state: SupplierState) -> str:
    if state["llm_success"] is False:
       return "fallback"
    
    elif state["llm_success"] and state["relevance"] == "无关":
        return "veto_node"
    else:
       return "aggregate"

def route_after_aggregate(state: SupplierState) -> str:
    if state["risk_level"] == "高风险" or state["relevance"] == "无法判断": 
        return "human_review"
    else:
        return END

builder = StateGraph(SupplierState)

builder.add_node("rule_check", rule_score_node)
builder.add_node("llm_judge", llm_score_node)
builder.add_node("fallback", fallback_node)
builder.add_node("aggregate", aggregate_node)
builder.add_node("human_review", human_review_node)
builder.add_node("retrieve_rules_node", retrieve_rules_node)
builder.add_node("veto_node", veto_node)

builder.add_edge(START, "rule_check")
builder.add_edge("rule_check", "retrieve_rules_node")
builder.add_edge("retrieve_rules_node", "llm_judge")
builder.add_conditional_edges("llm_judge", route_after_llm)
builder.add_conditional_edges("llm_judge", route_after_llm, ["fallback", "veto_node", "aggregate"])
builder.add_edge("fallback", "aggregate")
builder.add_conditional_edges("aggregate", route_after_aggregate, ["human_review", END])
builder.add_edge("human_review", END)
builder.add_edge("veto_node", END)


graph = builder.compile(checkpointer= InMemorySaver())

print(graph.get_graph().draw_mermaid())

def run_supplier(supplier: dict) -> dict:
    # 造 config，调用 graph.invoke，返回完整的 result
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = graph.invoke(supplier, config)
    return result



if __name__ == "__main__":   

    config = {"configurable": {"thread_id": "1"}}

    config2 = {"configurable": {"thread_id": "2"}}

    result1 = graph.invoke({
        "name": "测试化工有限公司",
        "years_established":2,
        "registered_capital": 100,
        "business_scope": "奶茶店",
        }, config)

    result2 = graph.invoke({
        #"name": "测试食品化工有限公司",
        "years_established":24,
        "registered_capital": 1500,
        "business_scope": "食品化工企业",
    }, config)

    result3 = graph.invoke({
        #"name": "测试食品化工有限公司",
        "years_established":24,
        "registered_capital": 1500,
        "business_scope": "食品添加剂企业",
    }, config2)

    #print(result1, result2, result3)
    #print(result1["reasons"])
    #print(result2["reasons"])
    #for snapshot in graph.get_state_history(config):
    #print(snapshot.next) 
    #print(snapshot.values)

    print(result3["reasons"])