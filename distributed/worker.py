import redis
import time
import sys
from collections import defaultdict

# --- 配置 ---
EDGE_FILE = "../data/edges.tsv"
DAMPING_FACTOR = 0.85

# --- 1. 获取 Worker ID 和总数 ---
if len(sys.argv) != 3:
    print("python worker.py [WORKER_ID] [NUM_WORKERS]")
    exit(1)

WORKER_ID = int(sys.argv[1])
NUM_WORKERS = int(sys.argv[2])

print(f"[Worker {WORKER_ID}] starting up...")

# --- 2. 连接 Redis ---
r = redis.Redis(decode_responses=True)
print(f"[Worker {WORKER_ID}] connected to Redis.")

# --- 3. 加载图结构，并分配任务 ---
#    为了模拟，每个 Worker 都加载完整的图结构(出链)，
#    但只负责计算自己那部分节点的 PR。
all_nodes = set()
out_links = defaultdict(list)
with open(EDGE_FILE, "r", encoding="utf-8") as f:
    for line in f:
        u, v = line.strip().split("\t")
        all_nodes.add(u)
        all_nodes.add(v)
        out_links[u].append(v)

N = len(all_nodes)
nodes_list = sorted(list(all_nodes))  # 必须排序以保证一致性

# (关键：分区)
# 根据 Worker ID 分配节点
my_nodes = []
for i, node in enumerate(nodes_list):
    if i % NUM_WORKERS == WORKER_ID:
        my_nodes.append(node)

print(f"[Worker {WORKER_ID}] will handle {len(my_nodes)} nodes ({N} in total)")

# --- 4. Worker 主循环 ---
last_signal = None
while True:
    signal = r.get("sync:signal")
    print(f"[Worker {WORKER_ID}] received signal {signal}")

    # 避免重复执行同一个命令
    if signal == last_signal:
        time.sleep(0.1)
        continue
    else:
        pass
        # print(f"[Worker {WORKER_ID}] received signal {signal}")

    last_signal = signal

    if signal == "SCATTER":
        # --- SCATTER 阶段 (Map) ---
        # 1. 获取上一轮(k-1)的所有 PR 分数
        ranks_k_minus_1 = r.hgetall("pr:ranks:k-1")

        pipe = r.pipeline(transaction=False)

        # 2. 遍历 *我负责* 的节点
        for node in my_nodes:
            # 3. 计算我 (node) 的贡献值
            rank = float(ranks_k_minus_1.get(node, 0))
            my_out_links = out_links[node]

            if not my_out_links:
                # --- ⚠️ 这是悬挂节点 (Dangling Node) ---
                # 修复：我们必须把它(rank)的贡献平均分配给 *所有* N 个节点
                # (这在分布式中是一个昂贵的操作，但对于算法的正确性是必须的)
                # contrib_per_node = rank / N

                # 为了性能，我们不真的去循环 N 个节点，
                # 而是把 *所有* 悬挂节点的贡献值累加到一个“全局信箱”
                # (注意：这是 PageRank 幂迭代的标准优化)
                # pipe.hincrbyfloat("pr:dangling_sum", "total", contrib_per_node)
                pipe.hincrbyfloat("pr:dangling_sum", "total", rank)
            else:

                contrib = rank / len(my_out_links)

                # 4. (Scatter) 把我的贡献值"邮寄"给我的邻居
                for out_node in my_out_links:
                    # 使用 HINCRBYFLOAT 原子性地累加到 "信箱"
                    pipe.hincrbyfloat("pr:mailboxes", out_node, contrib)

        pipe.execute()
        print(f"[Worker {WORKER_ID}] internal calculation done, reporting back to Controller...")
        # 5. 报告 Controller: "我完成了!"
        r.incr("sync:scatter_done")
        # print(f"[Worker {WORKER_ID}] Scatter 完成")


    elif signal == "GATHER":

        # --- GATHER 阶段 (Reduce) ---

        mailboxes = r.hgetall("pr:mailboxes")

        # 修复：获取所有悬挂节点贡献的总和

        # HGET 用于从 HASH 键中获取指定字段的值
        dangling_total_rank = float(r.hget("pr:dangling_sum", "total") or 0)
        dangling_contrib = (DAMPING_FACTOR * dangling_total_rank) / N

        base_rank = (1.0 - DAMPING_FACTOR) / N
        pipe = r.pipeline(transaction=False)

        # 遍历 *我负责* 的节点



        for node in my_nodes:
            # 3. 拿走我的"包裹" (来自正常链接)

            sum_contrib = float(mailboxes.get(node, 0))

            # 4. 套用最终公式

            new_rank = base_rank + (DAMPING_FACTOR * sum_contrib) + dangling_contrib

            pipe.hset(f"pr:partial_result:{WORKER_ID}", node, new_rank)

        pipe.execute()

        r.incr("sync:gather_done")
        print(f"[Worker {WORKER_ID}] gathering done...")
    elif signal == "SHUTDOWN":
        print(f"[Worker {WORKER_ID}] recv SHUTDOWN signal, exiting...")
        break

    else:
        # 闲置，等待 Controller
        time.sleep(0.1)