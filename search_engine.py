import json
import pickle
import numpy as np
from collections import defaultdict

documents = {}
with open("data/documents.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        obj = json.loads(line)
        documents[obj["url"]] = obj["text"]

urls = list(documents.keys())

with open("data/inverted.pkl", "rb") as f:
    inverted = pickle.load(f)

with open("data/doc_lengths.json", "r") as f:
    doc_lengths = json.load(f)

with open("data/pagerank.json", "r") as f:
    pagerank_scores = json.load(f)

N = len(documents)
avgdl = sum(doc_lengths.values()) / N


import math

k1 = 1.5
b = 0.75


def bm25_score(query_tokens, url):
    score = 0.0
    dl = doc_lengths[url]

    for term in query_tokens:
        if term not in inverted:
            continue

        posting = inverted[term]

        if url not in posting:
            continue

        tf = posting[url]
        df = len(posting)

        idf = math.log((N - df + 0.5) / (df + 0.5) + 1)

        score += idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / avgdl))

    return score
def get_candidate_docs(query_tokens):
    docs = set()
    for term in query_tokens:
        if term in inverted:
            docs |= set(inverted[term].keys())
    return docs

def search(query, topk=10, alpha=0.7, beta=0.3):
    tokens = query.lower().split()
    candidates = get_candidate_docs(tokens)

    if not candidates:
        return []

    results = []
    for url in candidates:
        bm25 = bm25_score(tokens, url)
        pr = pagerank_scores.get(url, 0.0)
        final = alpha * bm25 + beta * pr
        results.append((url, final, bm25, pr))

    results.sort(key=lambda x: x[1], reverse=True)
    return results[:topk]
def make_snippet(text, query_tokens, max_len=200):
    text = text.strip().replace("\n", " ")
    text_lower = text.lower()

    # 找到任意一个查询词的位置
    pos = -1
    for t in query_tokens:
        pos = text_lower.find(t)
        if pos != -1:
            break

    # 如果文本里没有出现关键词，直接截取前 max_len 字符
    if pos == -1:
        return text[:max_len] + "..." if len(text) > max_len else text

    # 在关键词附近截取一段窗口
    start = max(0, pos - 60)
    end = min(len(text), pos + 60)

    snippet = text[start:end]

    # 清理并返回
    snippet = snippet.strip()
    if len(snippet) > max_len:
        snippet = snippet[:max_len] + "..."

    return snippet



query = "11"
tokens = query.lower().split()

res = search(query)

for url, final, bm25, pr in res:
    text = documents[url]
    snippet = make_snippet(text, tokens)

    print("URL:", url)
    print("Final:", final)
    print("BM25:", bm25)
    print("PR:", pr)
    print("Snippet:", snippet)
    print()