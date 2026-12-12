from fastapi import FastAPI
from pydantic import BaseModel
from scoring import get_risk_level
from graph import run_supplier
from db import ScoreRecord, engine
from sqlmodel import Session, select
import json
from datetime import datetime, timezone
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI()

class SupplierInfo(BaseModel):
    name: str
    years_established: int      # 成立年限
    registered_capital: float   # 注册资本（万元）
    business_scope: str         # 经营范围


class ScoreResult(BaseModel):
    name: str
    score: int | None = None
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
    # 1. 用 result 里的数据造一个 ScoreRecord 对象
    record = ScoreRecord(
        name= result["name"],
        years_established= result["years_established"],      # 成立年限
        registered_capital= result["registered_capital"],   # 注册资本（万元）
        business_scope= result["business_scope"],        # 经营范围
        rule_score= result["rule_score"],             # 分数1
        llm_score= result["llm_score"],              # 分数2
        total_score= result.get("total_score")  ,            # 总分
        risk_level= result["risk_level"],    
        reasons= json.dumps(result["reasons"],ensure_ascii=False),
        created_at= datetime.now(timezone.utc)        #时间
    )

    # 2. 开一个 Session，把它存进去
    with Session(engine) as session:
        session.add(record)
        session.commit()
    return ScoreResult(
        name=result["name"], score=result.get("total_score"), risk_level=result["risk_level"], reasons=result["reasons"]
    )

@app.get("/history")
def get_history():
    with Session(engine) as session:
        records = session.exec(select(ScoreRecord).order_by(ScoreRecord.created_at.desc())).all()# 查出 ScoreRecord 表里的所有记录
        history= []
        for record in records:
            item = record.model_dump()
            item["reasons"] = json.loads(item["reasons"])
            history.append(item)
            return history
