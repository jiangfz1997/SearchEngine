

from fastapi import FastAPI, HTTPException, Query
from lxml.etree import QName
from pydantic import BaseModel
from typing import List
import time
from app.whoosh_engine import WhooshSearchEngine
# 导入刚才封装好的搜索引擎类
from app.search_engine import SearchEngine
from app.models.schema import *
app = FastAPI(title="My Search Engine API")

# 1. 在这里初始化引擎
# 这样服务器启动时会加载一次数据，之后请求都会非常快
# 假设你的 data 目录和 main.py 在同一级，或者在上一级，请根据实际路径调整
# 比如 data_dir="./data"
engine = SearchEngine(data_dir="../data")
whoosh_engine = WhooshSearchEngine(data_dir="../data")
@app.get("/search", response_model=SearchResponse)
def search_api(q: str, limit: int = 10):
    if not q:
        raise HTTPException(status_code=400, detail="Query string cannot be empty")

    start_time = time.time()

    # 调用引擎搜索
    results = engine.search(q, topk=limit)

    end_time = time.time()

    return {
        "query": q,
        "total_results": len(results),
        "time_taken": end_time - start_time,
        "results": results
    }


# 4. 健康检查接口 (可选)
@app.get("/")
def read_root():
    return {"status": "running", "msg": "Welcome to My Search Engine"}

@app.get(
    "/search/whoosh/{query}",
    response_model=SearchResponse

)
def whoosh_search_api(
        q: str = Query(..., ),
        limit: int = 10):

    if not q:
        raise HTTPException(status_code=400, detail="Query string cannot be empty")

    start_time = time.time()

    # 调用引擎搜索
    results = whoosh_engine.search(q, topk=limit)

    end_time = time.time()

    return {
        "query": q,
        "total_results": len(results),
        "time_taken": end_time - start_time,
        "results": results
    }