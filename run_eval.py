import pandas as pd
from graph import run_supplier
from main import SupplierInfo
import time
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

table = pd.read_csv(r"D:\supplier-agent\eval\eval_cases.csv",encoding="utf-8-sig")

#loc[条件, 列名] = 新值

table.loc[table["business_scope"].isna(), "business_scope"] = ""
#也可以这样写：table["business_scope"] = table["business_scope"].fillna("")

#print(table.head(3))
#print(table["business_scope"])


results = []                       # 循环前：准备一个空列表
for _, row in table.iterrows():
    info = SupplierInfo(
                        name=row["name"],
                        years_established=row["years_established"], 
                        registered_capital=row["registered_capital"], 
                        business_scope=row["business_scope"])
    time1 = time.perf_counter()
    result = run_supplier(info.model_dump())
    time2 = time.perf_counter()
    spend_time = time2 - time1

    results.append({
        "id": row["id"],
        "name": row["name"],
        "expected_result": row["expected_result"],
        "actual_result": result["risk_level"],
        "result_ok": row["expected_result"] == result["risk_level"],
        "expected_relevance": row["expected_relevance"],
        "actual_relevance": result["relevance"],
        "relevance_ok": row["expected_relevance"] == result["relevance"],
        "cited_rules": "; ".join(result["cited_rules"]),
        "reasons": "\n".join(result["reasons"]),
        "seconds": round(spend_time, 1),
        })
    df = pd.DataFrame(results)
    df.to_csv("eval/results.csv", index=False, encoding="utf-8-sig")

df = pd.DataFrame(results)
df.to_csv("eval/results.csv", index=False, encoding="utf-8-sig")
print(f"风险等级准确率：{df['result_ok'].mean():.0%}")
print(f"相关性准确率: {df['relevance_ok'].mean():.0%}")
print(f"平均耗时：{df['seconds'].mean():.1f}s")

