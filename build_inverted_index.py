import json
import pickle
from collections import defaultdict, Counter

# 输入文件路径
DOC_FILE = "data/documents.jsonl"
URL_FILE = "urls.txt"
EDGE_FILE = "data/edges.tsv"

# 输出文件路径
INVERTED_PKL = "inverted.pkl"
DOC_LENGTHS_JSON = "doc_lengths.json"

print("Loading documents...")

documents = {}
with open(DOC_FILE, "r", encoding="utf-8") as f:
    for line in f:
        obj = json.loads(line)
        url = obj["url"]
        text = obj["text"]
        documents[url] = text

print("Total documents loaded:", len(documents))

print("Building inverted index...")

# 倒排索引: { term: {url: tf} }
inverted = defaultdict(dict)

# 文档长度（BM25 需要）
doc_lengths = {}

for url, text in documents.items():
    tokens = text.lower().split()
    doc_lengths[url] = len(tokens)

    tf = Counter(tokens)  # 每个单词在文档中的频率

    for term, freq in tf.items():
        inverted[term][url] = freq

print("Inverted index built.")
print("Total unique terms:", len(inverted))

print("Saving inverted index as pickle...")
with open(INVERTED_PKL, "wb") as f:
    pickle.dump(inverted, f)

print("Saving document lengths...")
with open(DOC_LENGTHS_JSON, "w", encoding="utf-8") as f:
    json.dump(doc_lengths, f)

print("Done.")
