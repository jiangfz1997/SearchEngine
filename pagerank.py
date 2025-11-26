import json
import networkx as nx
import time
EDGE_FILE = "data/edges.tsv"

print("Building graph...")

G = nx.DiGraph()

# 从 edges.tsv 加载所有边
with open(EDGE_FILE, "r", encoding="utf-8") as f:
    for line in f:
        u, v = line.strip().split("\t")
        G.add_edge(u, v)

print("Graph built.")
print("Nodes:", G.number_of_nodes())
print("Edges:", G.number_of_edges())

print("Running PageRank...")
start_time = time.time()
pagerank_scores = nx.pagerank(G, alpha=0.85)

print("PageRank done.")
print(f"Total cost: {time.time() - start_time:.2f} s")

# 保存 PR 结果
with open("data/pagerank_0.json", "w", encoding="utf-8") as f:
    json.dump(pagerank_scores, f)
print("Saved PageRank to pagerank.json")
