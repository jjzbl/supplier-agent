import chromadb
from scoring import client
db = chromadb.PersistentClient(path="chroma_db")
collection = db.get_collection("rules")

#问题函数
def retrieve(question, k=3):
#对于问题的回复：
    response = client.models.embed_content(model="gemini-embedding-001",contents = question)
#回复的向量列表：
    results = collection.query(query_embeddings= [response.embeddings[0].values], n_results=k)
    return results



if __name__ == "__main__":
    questions1 = [
    "没有危化品经营许可证能准入吗？",
    "注册资本 500 万能拿几分？",
    "供应商要求付现金怎么办？",
    "奶茶店能当我们的供应商吗？",
    ]

    for i in questions1:
        test_result = retrieve(i)
        print(test_result["ids"])
        print(test_result["distances"])
   