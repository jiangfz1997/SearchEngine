import os
import json
from whoosh.index import create_in, open_dir
from whoosh.fields import Schema, TEXT, ID, STORED, NUMERIC
from whoosh.qparser import QueryParser
from whoosh.scoring import BM25F
from whoosh import highlight
import shutil


class WhooshSearchEngine:
    def __init__(self, index_dir="index_dir", data_dir="data"):
        self.index_dir = index_dir
        self.data_dir = data_dir

        # 1. 定义索引结构 (Schema)
        # ID: 存储 URL，唯一的
        # TEXT: 存储文本内容，analyzed=True 表示会进行分词
        # pagerank: 存数字，虽然 Whoosh 主要算 BM25，但我们可以把 PR 存进去
        self.schema = Schema(
            url=ID(stored=True, unique=True),
            content=TEXT(stored=True, analyzer=None),  # analyzer=None 意味着使用默认的英文分词
            pagerank=NUMERIC(stored=True, sortable=True)
        )

        # 2. 如果索引不存在，就创建；存在就直接加载
        if not os.path.exists(self.index_dir):
            print("正在构建 Whoosh 索引（这可能需要一点时间）...")
            self._build_index()
        else:
            print("发现现有索引，正在加载...")
            self.ix = open_dir(self.index_dir)

    def _build_index(self):
        """ 读取 jsonl 文件并建立 Whoosh 索引 """
        os.mkdir(self.index_dir)
        self.ix = create_in(self.index_dir, self.schema)
        writer = self.ix.writer()

        # 加载 PageRank
        pr_scores = {}
        try:
            with open(f"{self.data_dir}/pagerank.json", "r") as f:
                pr_scores = json.load(f)
        except FileNotFoundError:
            print("未找到 pagerank.json，PR 分数将默认为 0")

        # 读取文档并写入索引
        with open(f"{self.data_dir}/documents.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                url = obj["url"]
                text = obj["text"]
                pr = pr_scores.get(url, 0.0)

                # 写入 Whoosh
                writer.add_document(url=url, content=text, pagerank=pr)

        writer.commit()
        print("索引构建完成！")

    def search(self, query_str, topk=10):
        """ 执行搜索 """
        results_data = []

        # 使用默认的查询解析器搜索 'content' 字段
        with self.ix.searcher(weighting=BM25F(B=0.75, K1=1.5)) as searcher:
            query = QueryParser("content", self.ix.schema).parse(query_str)

            # 搜索 (limit 可以稍微大一点，方便后续如果你想手动重排序)
            results = searcher.search(query, limit=topk)

            # 设置高亮 (Snippet) 的格式
            results.fragmenter.maxchars = 200
            results.fragmenter.surround = 50

            for hit in results:
                # Whoosh 的 score 默认就是 BM25
                bm25_score = hit.score
                pr_score = hit.get("pagerank", 0)

                # 注意：Whoosh 默认只按 BM25 排序。
                # 如果你想完全复刻你的公式 (0.7*BM25 + 0.3*PR)，
                # 你可以在这里拿到两者的分，自己再算一遍 final_score 并重新排序。
                final_score = 0.7 * bm25_score + 0.3 * pr_score

                snippet = hit.highlights("content")  # 自动生成高亮摘要

                results_data.append({
                    "url": hit["url"],
                    "score": final_score,  # 这里展示混合分数
                    "bm25": bm25_score,
                    "pagerank": pr_score,
                    "snippet": snippet if snippet else hit["content"][:200]
                })

        # 按我们要的混合分数手动排个序
        results_data.sort(key=lambda x: x["score"], reverse=True)
        return results_data[:topk]


# --- 测试代码 ---
if __name__ == "__main__":
    # 初始化 (第一次运行会生成 index_dir 文件夹)
    # 请确保你的 data 文件夹在当前目录下，或者修改路径
    engine = WhooshSearchEngine(data_dir="../../data")

    query = "american"
    print(f"正在搜索: {query}")

    results = engine.search(query)

    for res in results:
        print("-" * 50)
        print(f"URL: {res['url']}")
        print(f"Final: {res['score']:.4f} (BM25: {res['bm25']:.4f} + PR: {res['pagerank']:.4f})")
        print(f"Snippet: {res['snippet']}")