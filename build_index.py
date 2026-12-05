from scoring import client
import chromadb

db = chromadb.PersistentClient(path="chroma_db")
collection = db.get_or_create_collection("rules")#条列切对应表
rules_chapter = db.get_or_create_collection("rules_chapter")#章节切对应表
rules_fixed50 = db.get_or_create_collection("rules_fixed50")#字数切对应表
#读取文件
with open(r"docs\客商准入规则.md", encoding="utf-8") as f:
    text = f.read()

#按照条例切
text_slice = text.splitlines()
result = []
for i in text_slice:
    if i.startswith("**第"):
        result.append(i)

#按照章节切
chapter_slice = text.split("## ")[1:]

#按照字数切
words_slice = []
for n in range(0, len(text), 50):
    words_slice.append(text[n:n+50])

#print(len(text_slice))
#print(result[0:2])
#print(len(chapter_slice))
print(len(words_slice))

###ids
#print(result[0].split("**"))
#条例ids
ids = []
for n in result:
    ids.append(n.split("**")[1])
#print(ids)
#另外两个用 range(len(块列表)) 循环，拼成 f"c{i}"

#章节ids
ids_chapter = []
for i in range(len(chapter_slice)):
    ids_chapter.append(f"b{i}")
#字数ids
ids_text = []
for i in range(len(words_slice)):
    ids_text.append(f"c{i}")

def build(chunks, collection, ids):
    vectors = []
    response = client.models.embed_content(model="gemini-embedding-001",contents = chunks)
    for j in response.embeddings:
        vectors.append(j.values)
    collection.upsert(ids=ids,documents=chunks,embeddings=vectors)
   

build(result, collection, ids)
build(chapter_slice, rules_chapter, ids_chapter)
build(words_slice,rules_fixed50,ids_text)


print(collection.count())
print(rules_chapter.count())
print(rules_fixed50.count())
print(collection)