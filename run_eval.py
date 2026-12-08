import pandas as pd
from graph import run_supplier
import uuid
from main import SupplierInfo

table = pd.read_csv(r"D:\supplier-agent\eval\eval_cases.csv",encoding="utf-8-sig")

#loc[条件, 列名] = 新值

table.loc[table["business_scope"].isna(), "business_scope"] = ""
#也可以这样写：table["business_scope"] = table["business_scope"].fillna("")

#print(table.head(3))
print(table["business_scope"])

correct = 0 
for _, row in table.iterrows():
    info = SupplierInfo(
                        name=row["name"],
                        years_established=row["years_established"], 
                        registered_capital=row["registered_capital"], 
                        business_scope=row["business_scope"])
    result = run_supplier(info.model_dump())
    # ② 循环里：比较 result 的风险等级 和 row 里的期望结果
    #    对了 → 计数器加 1；错了 → print 出公司名、期望、实际
    if result["risk_level"] == row["expected_result"]:
        correct +=1
    else:
        print(f"{row['name']},期望：{row['expected_result']} 实际： {result['risk_level']}")

    print(f"风险等级准确率：{correct / len(table):.0%}")
    
    