from fastapi import FastAPI
from pydantic import BaseModel
from scoring import get_risk_level
from graph import run_supplier
import uuid

app = FastAPI()

class SupplierInfo(BaseModel):
    name: str
    years_established: int      # 成立年限
    registered_capital: float   # 注册资本（万元）
    business_scope: str         # 经营范围


class ScoreResult(BaseModel):
    name: str
    score: int
    risk_level: str
    reasons: list[str]

@app.get("/")
def health_check():
    return {"status":"ok"}

@app.post("/score", response_model=ScoreResult)
def score_supplier(info: SupplierInfo):
    score = 0
    reasons = []

    if info.years_established >=5:
        score +=50
        reasons.append("成立满 5 年，经营相对稳定")

    else:
        score += 20
        reasons.append("成立不足 5 年，需关注经营稳定性")

    if info.registered_capital >= 1000:
        score += 50
        reasons.append("注册资本较高")
    else:
        score += 20
        reasons.append("注册资本偏低")

    risk_level = get_risk_level(score)

    return ScoreResult(
        name=info.name, score=score, risk_level=risk_level, reasons=reasons

    )

@app.post("/score_ai", response_model=ScoreResult)
def score_supplier_ai(info: SupplierInfo):
    result = run_supplier(info.model_dump())
    return ScoreResult(
        name=result["name"], score=result["total_score"], risk_level=result["risk_level"], reasons=result["reasons"]
        
    )

