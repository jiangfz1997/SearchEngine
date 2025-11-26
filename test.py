import gzip
import json

from warcio.archiveiterator import ArchiveIterator
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import tldextract

warc_file = "data/web.warc.gz"

print("Pass 1: Collecting all URLs ...")
all_urls = set()

with gzip.open(warc_file, 'rb') as stream:
    for record in ArchiveIterator(stream):
        if record.rec_type != 'response':
            continue

        ctype = record.http_headers.get_header('Content-Type')
        if not ctype or not ctype.startswith('text/html'):
            continue

        url = record.rec_headers.get_header('WARC-Target-URI')
        if not url:
            continue

        all_urls.add(url)

print("Total HTML pages:", len(all_urls))


def normalize_url(base, link):
    # 0. 去除前后空格
    link = link.strip()

    # 1. 过滤明显不是 URL 的垃圾值
    if not link:
        return None

    # 邮件
    if link.startswith("mailto:"):
        return None

    # 电话
    if link.startswith("tel:"):
        return None

    # javascript 事件
    if link.startswith("javascript:"):
        return None

    # 纯文本（检测是否含空格 + 中文）
    if " " in link:
        return None
    if any('\u4e00' <= c <= '\u9fff' for c in link):  # 中文字符
        return None

    # 2. 尝试补全相对路径
    try:
        abs_url = urljoin(base, link)
    except Exception:
        return None

    # 3. 尝试检查 URL 格式是否合规
    try:
        parsed = urlparse(abs_url)
        # 必须有 scheme & netloc
        if not parsed.scheme or not parsed.netloc:
            return None
    except Exception:
        return None

    # 4. 去除 fragment (#xxx)
    abs_url = abs_url.split('#')[0]

    # 5. 去除 query（可选，看你项目需求）
    try:
        parsed2 = urlparse(abs_url)
        abs_url = parsed2._replace(query="").geturl()
    except Exception:
        return None

    return abs_url



print("Pass 2: Extracting docs & links ...")

documents = {}
edges = []

with gzip.open(warc_file, 'rb') as stream:
    for record in ArchiveIterator(stream):
        if record.rec_type != 'response':
            continue

        ctype = record.http_headers.get_header('Content-Type')
        if not ctype or not ctype.startswith('text/html'):
            continue

        url = record.rec_headers.get_header('WARC-Target-URI')
        if url not in all_urls:
            continue

        html = record.content_stream().read()
        soup = BeautifulSoup(html, 'lxml')

        # -------- 文本处理 --------
        text = soup.get_text(separator=' ', strip=True)
        documents[url] = text

        # -------- 链接提取 --------
        for a in soup.find_all('a', href=True):
            dest = normalize_url(url, a['href'])

            if dest in all_urls:
                edges.append((url, dest))
with open("data/documents.jsonl", "w", encoding="utf-8") as f:
    for url, text in documents.items():
        f.write(json.dumps({"url": url, "text": text}, ensure_ascii=False) + "\n")
with open("data/edges.tsv", "w", encoding="utf-8") as f:
    for u, v in edges:
        f.write(f"{u}\t{v}\n")
with open("urls.txt", "w", encoding="utf-8") as f:
    for u in documents.keys():
        f.write(u + "\n")
print("Parsed documents:", len(documents))
print("Parsed edges:", len(edges))