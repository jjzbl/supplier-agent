from scoring import client
import chromadb

db = chromadb.PersistentClient(path="chroma_db")
collection = db.get_or_create_collection("rules")

with open(r"docs\客商准入规则.md", encoding="utf-8") as f:
    text = f.read()
    
text_slice = text.splitlines()
result = []
for i in text_slice:
    if i.startswith("**第"):
        result.append(i)

response = client.models.embed_content(model="gemini-embedding-001",contents = result)
#print(len(text_slice))
#print(result[0:2])

vectors = []
for j in response.embeddings:
    vectors.append(j.values)
#print(len(vectors))
#print(len(vectors[0]))

#print(result[0].split("**"))
ids = []
for n in result:
    ids.append(n.split("**")[1])
#print(ids)

collection.upsert(ids=ids,documents=result,embeddings=vectors)
print(collection.count())