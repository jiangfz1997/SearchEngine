import json
import pickle
import math


class SearchEngine:
    def __init__(self, data_dir="data"):
        """
        初始化搜索引擎：加载所有数据到内存中
        """
        self.data_dir = data_dir
        self.k1 = 1.5
        self.b = 0.75
        self.alpha = 0.7  # BM25 权重
        self.beta = 0.3  # PageRank 权重

        print("正在加载搜索引擎数据...")
        self._load_data()
        print("数据加载完成！")

    def _load_data(self):
        # 1. 加载文档内容
        self.documents = {}
        with open(f"{self.data_dir}/documents.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                self.documents[obj["url"]] = obj["text"]

        # 2. 加载倒排索引
        with open(f"{self.data_dir}/inverted.pkl", "rb") as f:
            self.inverted = pickle.load(f)

        # 3. 加载文档长度
        with open(f"{self.data_dir}/doc_lengths.json", "r") as f:
            self.doc_lengths = json.load(f)

        # 4. 加载 PageRank 分数
        with open(f"{self.data_dir}/pagerank.json", "r") as f:
            self.pagerank_scores = json.load(f)

        # 计算全局统计量
        self.N = len(self.documents)
        self.avgdl = sum(self.doc_lengths.values()) / self.N

    def bm25_score(self, query_tokens, url):
        score = 0.0
        dl = self.doc_lengths.get(url, 0)  # 安全获取，防止报错

        for term in query_tokens:
            if term not in self.inverted:
                continue

            posting = self.inverted[term]
            if url not in posting:
                continue

            tf = posting[url]
            df = len(posting)

            # 这里的 N 使用 self.N
            idf = math.log((self.N - df + 0.5) / (df + 0.5) + 1)
            score += idf * (tf * (self.k1 + 1)) / (tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl))

        return score

    def get_candidate_docs(self, query_tokens):
        docs = set()
        for term in query_tokens:
            if term in self.inverted:
                docs |= set(self.inverted[term].keys())
        return docs

    def make_snippet(self, text, query_tokens, max_len=400):
        text = text.strip().replace("\n", " ")
        text_lower = text.lower()

        pos = -1
        for t in query_tokens:
            pos = text_lower.find(t)
            if pos != -1:
                break

        if pos == -1:
            return text[:max_len] + "..." if len(text) > max_len else text

        start = max(0, pos - 60)
        end = min(len(text), pos + 60)
        snippet = text[start:end]

        snippet = snippet.strip()
        if len(snippet) > max_len:
            snippet = snippet[:max_len] + "..."
        return snippet

    def search(self, query, topk=10):
        tokens = query.lower().split()
        candidates = self.get_candidate_docs(tokens)

        if not candidates:
            return []

        results = []
        for url in candidates:
            bm25 = self.bm25_score(tokens, url)
            pr = self.pagerank_scores.get(url, 0.0)
            final = self.alpha * bm25 + self.beta * pr

            text = self.documents.get(url, "")
            snippet = self.make_snippet(text, tokens)

            results.append({
                "url": url,
                "score": final,
                "bm25": bm25,
                "pagerank": pr,
                "snippet": snippet
            })

        # 按 final score 排序
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:topk]


if __name__ == "__main__":
    engine = SearchEngine(data_dir="../../data")
    res = engine.search("11")
    print(res)