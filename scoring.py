import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from typing import Literal
from fastapi import HTTPException
from google.genai import errors
from pydantic import BaseModel, ValidationError
import logging

logger = logging.getLogger(__name__)

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL_CANDIDATES = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"]

class ScopeJudgment(BaseModel):
    relevance: Literal["高度相关", "部分相关", "无关", "无法判断"]
    reason: str
    cited_rules: list[str]


LOW_RISK_MIN_SCORE = 80
MEDIUM_RISK_MIN_SCORE = 50
MIN_SCORE = 0
MAX_SCORE = 100#首先这个地方就把几个分数段直接用变量给代替了


def get_risk_level(score: int | float) -> str:#现在看来这里补充的主要是输入的时候不是数字分数以及分数超出合理范围的情况
    """根据供应商总分返回风险等级。"""#这里的写法感觉像是给大模型来读的
    if isinstance(score, bool) or not isinstance(score, (int, float)):#不知道isinstance是干什么的。看到了解释Return whether an object is an instance of a class or of a subclass thereof也不太明白
        raise TypeError(f"score 必须是数字，收到的是 {type(score).__name__}")#但是可以估计的就那个传入的分数不是数字的情况

    if not MIN_SCORE <= score <= MAX_SCORE:
        raise ValueError(f"score 必须在 {MIN_SCORE} 到 {MAX_SCORE} 之间，收到的是 {score}")#这里应该是规定了我们的分数范围不可以超过100也不可以低于0 之前我们是没有的

    if score >= LOW_RISK_MIN_SCORE:#从这里开始的一段就跟上面以前的函数是一样的一个意思了
        return "低风险"
    if score >= MEDIUM_RISK_MIN_SCORE:
        return "中风险"
    return "高风险"

def judge_scope(business_scope: str, rules: list[str], name: str) -> ScopeJudgment:
    #"\n".join(["苹果", "香蕉", "橙子"])    # → "苹果\n香蕉\n橙子"，每个占一行
    rules_text = "\n".join(rules)
    prompt = (
     "你是化工贸易公司的客商准入审核助手。"
        "请判断下面这家供应商与化工原料、大宗商品贸易的相关程度，"
        "relevance 只能是：高度相关、部分相关、无关、无法判断 之一；reason 用一句话说明理由。\n\n"
        "如果经营范围为空，或者写得太笼统、经营范围看不出具体经营什么的，relevance 就填'无法判断',只要能看出具体经营什么（哪怕跟化工完全无关），就按实际判断，不要选'无法判断'。\n\n"
        f"经营范围：{business_scope} \n\n"
        f"企业名称：{name} \n\n"
        f"请参考下面这些准入规则条款来判断: 相关准入规则：\n{rules_text}\n\n"
        "在 cited_rules 里列出你依据的条号（比如「第十九条」）"
     
    )

    for model_name in MODEL_CANDIDATES:
        try:
            response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ScopeJudgment,
                ),
            )
            return ScopeJudgment.model_validate_json(response.text)
        
        except errors.APIError as e:
            logger.warning(f"模型 {model_name} 调用失败：{e}")
        except  ValidationError as e:
            logger.warning(f"模型 {model_name} 返回格式不对：{e}")
        except Exception as e:
            logger.warning(f"模型 {model_name} 出现其他错误（{type(e).__name__}）：{e}")


    # 循环走完都没有 return，说明所有模型都失败了
    logger.error("所有候选模型都调用失败")
    raise HTTPException(status_code=503, detail="AI 服务暂时不可用，请稍后重试")