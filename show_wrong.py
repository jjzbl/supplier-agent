import pandas as pd

df = pd.read_csv("eval/results.csv", encoding="utf-8-sig")

wrong = df.loc[
    (df["result_ok"] == False) | (df["relevance_ok"] == False),
    ["id", "name", "expected_result", "actual_result", "expected_relevance", "actual_relevance"],
]
print(wrong)