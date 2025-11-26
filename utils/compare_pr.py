import json
import math

# --- 配置 ---
FILE_NETWORKX = "../data/pagerank_0.json"
FILE_DISTRIBUTED = "../data/pagerank_distribute.json"
TOLERANCE = 1.0e-5  # 容差：百万分之一

# --- 载入两个文件 ---
print(f"正在载入基准文件: {FILE_NETWORKX}")
with open(FILE_NETWORKX, "r") as f:
    pr_networkx = json.load(f)

print(f"正在载入实验文件: {FILE_DISTRIBUTED}")
with open(FILE_DISTRIBUTED, "r") as f:
    pr_distributed = json.load(f)

print("--- 开始对比 ---")

# 1. 检查节点数量
keys_nx = set(pr_networkx.keys())
keys_dist = set(pr_distributed.keys())

if keys_nx != keys_dist:
    print("❌ 失败：两个文件的 URL 列表（节点）不一致！")
    print(f"NetworkX 有 {len(keys_nx)} 个节点, 分布式有 {len(keys_dist)} 个节点。")
    print("只在 NetworkX 中:", keys_nx - keys_dist)
    print("只在 分布式 中:", keys_dist - keys_nx)
    exit(1)

print(f"✅ 节点数量一致 (共 {len(keys_nx)} 个节点)。")

# 2. 检查所有 PageRank 值的总和 (它们都应该非常接近 1.0)
sum_nx = sum(pr_networkx.values())
sum_dist = sum(pr_distributed.values())

print(f"NetworkX (基准) 总和: {sum_nx}")
print(f"分布式 (实验) 总和: {sum_dist}")

if not math.isclose(sum_nx, 1.0, abs_tol=TOLERANCE) or not math.isclose(sum_dist, 1.0, abs_tol=TOLERANCE):
    print("⚠️ 警告：PageRank 总和不接近 1.0。算法可能存在 'rank sink' (等级沉没) 问题。")
else:
    print("✅ PageRank 总和接近 1.0。")

# 3. 逐个对比每个 URL 的 PageRank 值
mismatched_nodes = 0
for url in keys_nx:
    val_nx = pr_networkx[url]
    val_dist = pr_distributed.get(url)

    # 使用 math.isclose 来在容差范围内对比浮点数
    if not math.isclose(val_nx, val_dist, rel_tol=TOLERANCE, abs_tol=TOLERANCE):
        mismatched_nodes += 1
        if mismatched_nodes < 5:  # 只打印前 5 个错误
            print(f"  -> 节点 {url} 不匹配: 基准={val_nx}, 实验={val_dist}")

if mismatched_nodes > 0:
    print(f"\n❌ 失败：共有 {mismatched_nodes} 个节点的 PageRank 值超出容差范围！")
    print("您的分布式算法实现存在 Bug。")
else:
    print(f"\n✅✅✅ 巨大成功！所有 {len(keys_nx)} 个节点的 PageRank 值均在容差范围内！")
    print("您的分布式算法与 NetworkX 的标准实现结果一致！")