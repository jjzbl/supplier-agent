from sqlmodel import SQLModel, create_engine, Field
from datetime import datetime

class ScoreRecord(SQLModel,table=True):
    #定义一个类 Company，继承 SQLModel，括号里加 table=True，表示「这是一张表」。字段：
    #id：整数，主键，自动编号：
    id: int | None = Field(default=None, primary_key=True)
    name: str                   # 公司名称
    years_established: int      # 成立年限
    registered_capital: float   # 注册资本（万元）
    business_scope: str         # 经营范围
    rule_score: int             # 分数1
    llm_score: int              # 分数2
    total_score: int | None = None           # 总分
    risk_level: str    
    reasons: str
    created_at: datetime        #时间

engine = create_engine("sqlite:///supplier.db")

SQLModel.metadata.create_all(engine)