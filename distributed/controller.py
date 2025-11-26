import redis
import json
import time
import math
from collections import defaultdict

# --- 配置 ---
EDGE_FILE = "../data/edges.tsv"
URL_FILE = "../data/urls.txt"
FINAL_PR_FILE = "../data/pagerank_distribute.json"  # 最终输出的文件名 (和您 search.py 里的一致)

NUM_WORKERS = 4  # 模拟 4 个 Worker Pod
MAX_ITERATIONS = 100  # 最大迭代次数
DAMPING_FACTOR = 0.85
CONVERGENCE_THRESHOLD = 1.0e-6  # 收敛阈值
# --- 1. 连接 Redis ---
r = redis.Redis(decode_responses=True)
try:
    r.ping()
    print("Connected to Redis!")
except Exception as e:
    print(f"Cannot connect to Redis: {e}")
    exit(1)

# --- 2. 加载图结构 (只需要节点列表和出度) ---
print("Loading graph structure...")
all_nodes = set()
out_links_count = defaultdict(int)
with open(EDGE_FILE, "r", encoding="utf-8") as f:
    for line in f:
        u, v = line.strip().split("\t")
        all_nodes.add(u)
        all_nodes.add(v)
        out_links_count[u] += 1

N = len(all_nodes)
print(f"graph loaded: {N} nodes.")
# --- 3. 初始化 PageRank (k=0) ---
print("cleaning old redis data and initializing PageRank...")
# 清理旧数据
for key in r.scan_iter("pr:*"):
    r.delete(key)
for key in r.scan_iter("sync:*"):
    r.delete(key)
r.delete("sync:signal")      # ⬅️ 确保 signal 键被清除
r.delete("sync:scatter_done")
r.delete("sync:gather_done")
# 初始化所有节点的 PR 值为 1/N
# 我们使用两个 HASH，一个存当前轮(k)，一个存上一轮(k-1)
# 这样便于比较收敛性
init_rank = 1.0 / N
pipe = r.pipeline()
pipe.delete("pr:ranks:k")
pipe.delete("pr:ranks:k-1")
for node in all_nodes:
    pipe.hset("pr:ranks:k-1", node, init_rank)
pipe.execute()

# --- 4. 主迭代循环 ---
start_time = time.time()
for i in range(MAX_ITERATIONS):
    print(f"\n___ Iteration {i+1}/ {MAX_ITERATIONS} started ___")

    # a. 清理上一轮的信箱和同步标志
    r.delete("pr:mailboxes")  # 我们用一个 HASH 作为所有信箱
    r.delete("pr:dangling_sum")  # ⬅️ **新增这一行**
    r.set("sync:scatter_done", 0)
    r.set("sync:gather_done", 0)

    # b. (Scatter 阶段) 广播任务给所有 Worker
    #    (这里我们简单地设置一个标志位，Worker 会轮询)
    print("-> Scattering...")
    r.set("sync:signal", "SCATTER")

    # c. 等待所有 Worker 完成 Scatter
    while int(r.get("sync:scatter_done") or 0) < NUM_WORKERS:
        time.sleep(0.1)

    print("-> Scatter done. Start Gather...")

    # d. (Gather 阶段) 广播任务给所有 Worker
    r.set("sync:signal", "GATHER")

    # e. 等待所有 Worker 完成 Gather
    while int(r.get("sync:gather_done") or 0) < NUM_WORKERS:
        time.sleep(0.1)

    print("-> Gather done. Checking convergence...")

    # f. (收敛检查)
    #    在真实世界中，我们会比较 k 和 k-1。
    #    为了简化，我们也可以在这里比较(但效率低)，或者在 Worker 中比较。
    #    更简单的方法是：直接重命名，准备下一轮。

    print("-> Merging partial PageRank results...")

    # 1. 收集所有 Worker 的部分结果
    all_results = {}

    for wid in range(NUM_WORKERS):
        partial_key = f"pr:partial_result:{wid}"
        partial = r.hgetall(partial_key)

        # 合并
        for node, rank in partial.items():
            all_results[node] = float(rank)

    # 2. 清空旧的 pr:ranks:k
    r.delete("pr:ranks:k")

    # 3. 排序后写入（保证稳定计算顺序）
    pipe = r.pipeline()
    for node in sorted(all_results.keys()):
        pipe.hset("pr:ranks:k", node, all_results[node])
    pipe.execute()

    if not r.exists("pr:ranks:k-1"):
        r.rename("pr:ranks:k", "pr:ranks:k-1")
        print("Initialized k-1")
        continue

    prev = r.hgetall("pr:ranks:k-1")
    curr = r.hgetall("pr:ranks:k")

    diff = 0.0
    for node, curr_val in curr.items():
        diff += abs(float(curr_val) - float(prev.get(node, 0.0)))

    print(f"Iteration {i + 1}, diff = {diff}")

    if diff < CONVERGENCE_THRESHOLD:
        print("Converged!")
        break

    # 未收敛：把 k 覆盖成 k-1
    r.delete("pr:ranks:k-1")
    r.rename("pr:ranks:k", "pr:ranks:k-1")

print(f"\n--- Calculation Done ( {MAX_ITERATIONS} round in total) ---")
print(f"Total cost: {time.time() - start_time:.2f} s")

# --- 5. 停止 Worker 并保存结果 ---
r.set("sync:signal", "SHUTDOWN")

print("Saving final PageRank results...")
final_ranks = r.hgetall("pr:ranks:k-1")
# 转换分数为 float
final_ranks = {node: float(rank) for node, rank in final_ranks.items()}

with open(FINAL_PR_FILE, "w", encoding="utf-8") as f:
    json.dump(final_ranks, f)

print(f" PageRank saved to {FINAL_PR_FILE}")
print("Controller exited")