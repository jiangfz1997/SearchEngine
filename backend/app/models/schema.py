from pydantic import BaseModel
from typing import List

class SearchResultItem(BaseModel):
    url: str
    score: float
    bm25: float
    pagerank: float
    snippet: str


class SearchResponse(BaseModel):
    query: str
    total_results: int
    time_taken: float
    results: List[SearchResultItem]
