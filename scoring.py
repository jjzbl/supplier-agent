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

def get_risk_level(score: int) -> str:
    if score >= 80:
        return "低风险"
    elif score >= 50:
        return "中风险"
    else:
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