# -*- coding: utf-8 -*-
"""
每月检查 Ancha Xu 是否有新发表论文。
1. 从 content/zh/publications.md 提取已收录论文的 DOI 和标题。
2. 通过 CrossRef API 检索最近的候选论文。
3. 输出尚未收录的候选论文（JSON 打印到 stdout），供 Kimi 核对后写入网页。
"""
import json
import re
import sys
import urllib.request
import pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent
PUB_MD = REPO / "content" / "zh" / "publications.md"


def existing_entries():
    text = PUB_MD.read_text(encoding="utf-8")
    dois = set(d.lower() for d in re.findall(r"DOI:\s*([0-9]+\.[0-9]+/\S+?)(?:\s|$|\))", text, re.I))
    dois |= set(d.lower() for d in re.findall(r"doi\.org/([0-9]+\.[0-9]+/\S+?)(?:\)|\s|$)", text, re.I))
    # 标题：已有条目中引号包裹的论文标题
    titles = set(re.findall(r'["\u201c](.+?)["\u201d]', text))
    return dois, titles


def fetch_candidates(months=13, rows=30):
    """检索最近 months 个月内 Ancha Xu 署名的新论文。"""
    from datetime import date, timedelta
    since = (date.today() - timedelta(days=months * 31)).isoformat()
    url = (
        "https://api.crossref.org/works?"
        "query.author=Ancha+Xu&rows={rows}"
        "&filter=from-pub-date:{since}"
        "&sort=published&order=desc"
        "&select=DOI,title,author,published,container-title,type"
    ).format(rows=rows, since=since)
    req = urllib.request.Request(url, headers={"User-Agent": "homepage-update/1.0 (mailto:xuancha@mail.zjgsu.edu.cn)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    return data.get("message", {}).get("items", [])


def main():
    dois, titles = existing_entries()
    items = fetch_candidates()
    new = []
    for it in items:
        doi = (it.get("DOI") or "").lower()
        title = (it.get("title") or [""])[0]
        if not doi or not title:
            continue
        if doi in dois:
            continue
        if any(t.lower().strip() == title.lower().strip() for t in titles):
            continue
        authors = []
        has_ancha_xu = False
        for a in it.get("author", []):
            name = " ".join(p for p in [a.get("given"), a.get("family")] if p)
            authors.append(name)
            given = (a.get("given") or "").lower().replace(".", "")
            family = (a.get("family") or "").lower()
            # 只保留作者列表里确实有 Ancha Xu 的论文（排除同名误报）
            if family == "xu" and (given == "ancha" or given == "a"):
                has_ancha_xu = True
        if not has_ancha_xu:
            continue
        new.append({
            "doi": it["DOI"],
            "title": title,
            "authors": authors,
            "journal": (it.get("container-title") or [""])[0],
            "published": it.get("published", {}).get("date-parts", [[None]])[0],
        })
    print(json.dumps({"existing_doi_count": len(dois), "candidates": new}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main())
