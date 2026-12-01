"""Part 6 — GraphRAG: answer by walking the knowledge graph, not by ranking chunks.

    seeds     entities/symbols named in the question  +  pages BM25 likes best
    expand    breadth-first walk up to `hops`, skipping structural edges and hub nodes
    textualize  typed facts  "head -[REL]-> tail  (source; evidence)"  + best chunk per reached page

Global/community summaries (Edge et al., 2024) are a stretch goal; this is the *local* variant.

    python -m kb.graph_rag "Can I use the 3D view together with map mode?"
    python -m kb.graph_rag --related "map mode"
"""
from __future__ import annotations

import argparse
import re
from collections import deque
from functools import lru_cache

from . import llm
from .flat_rag import generate
from .graph_build import canon, load
from .retriever import get_retriever, rrf, tokenize

SKIP_RELATIONS = {"IN_SECTION", "NEXT", "MEMBER_OF"}   # structural: they connect everything to everything
HUB_DEGREE = 40                                        # do not expand *through* nodes busier than this
MAX_FACTS = 40
MAX_PAGES = 6


@lru_cache(maxsize=1)
def graph():
    return load()


def _label(g, n: str) -> str:
    return g.nodes[n].get("label", n)


# --------------------------------------------------------------------------- seeds
def seeds(question: str, g=None, k_pages: int = 3) -> list[str]:
    """Return seed node ids for the question, most specific first, no duplicates:
      1. every Symbol / Entity node whose canonical label occurs in the question
         (match whole words; for single-word labels require length >= 4 to avoid noise),
      2. the pages of the top-`k_pages` BM25 chunks for the question ("page:<slug>").
    """
    g = g or graph()
    q = question.lower()
    entities = [n for n, d in g.nodes(data=True)
                if d.get("type") in {"Symbol", "Feature", "Method", "Option", "Event", "Library", "Mode", "Component", "Value"}]
    entities.sort(key=lambda n: (-len(str(g.nodes[n].get("label", ""))), n))
    found: list[str] = []
    for n in entities:
        label = str(g.nodes[n].get("label", "")).strip().lower()
        if not label or (len(label) < 4 and " " not in label):
            continue
        if re.search(r"(?<![a-z0-9_])" + re.escape(label) + r"(?![a-z0-9_])", q):
            found.append(n)
    for hit in get_retriever().search(question, k_pages):
        node = f"page:{hit['slug']}"
        if node in g and node not in found:
            found.append(node)
    return found


# --------------------------------------------------------------------------- expand
def expand(g, start: list[str], hops: int = 2) -> tuple[set[str], list[tuple]]:
    """Breadth-first walk from the seeds over edges in BOTH directions (g.out_edges and
    g.in_edges), up to `hops` steps. Ignore edges whose relation is in SKIP_RELATIONS.
    A node with total degree > HUB_DEGREE may be reached but is not expanded further
    (seeds are always expanded). Returns (visited nodes, list of traversed edges as
    (u, v, data) tuples, each edge once)."""
    seeds_set = set(start)
    nodes = set(start)
    distance = {n: 0 for n in start}
    queue = deque(start)
    edges: list[tuple] = []
    seen_edges: set[tuple] = set()
    while queue:
        node = queue.popleft()
        depth = distance[node]
        if depth >= hops or (node not in seeds_set and g.degree(node) > HUB_DEGREE):
            continue
        incident = list(g.out_edges(node, data=True)) + list(g.in_edges(node, data=True))
        for u, v, data in incident:
            if data.get("relation") in SKIP_RELATIONS:
                continue
            edge_id = (u, v, data.get("relation"), data.get("layer"), data.get("source"), data.get("evidence"))
            if edge_id not in seen_edges:
                seen_edges.add(edge_id)
                edges.append((u, v, data))
            other = v if u == node else u
            if other not in nodes:
                nodes.add(other)
                distance[other] = depth + 1
                queue.append(other)
    return nodes, edges


# --------------------------------------------------------------------------- textualize
def _edge_score(d: dict, question_tokens: set[str], g, u, v) -> float:
    """Prefer semantic (llm) edges and edges whose endpoints share words with the question."""
    words = set(tokenize(_label(g, u) + " " + _label(g, v)))
    return {"llm": 3.0, "derived": 1.0}.get(d.get("layer"), 0.5) + len(words & question_tokens)


def textualize(g, question: str, nodes: set[str], edges: list[tuple]) -> tuple[str, list[str]]:
    """Turn the subgraph into LLM context. Returns (context text, page slugs used).

    * Facts: keep llm-layer and RELATED/LINKS_TO/MENTIONS edges, rank them with _edge_score,
      keep the top MAX_FACTS, one line each:
          Chart.layout -[REQUIRES]-> chart.load   [graph-nexus-api-chart-layout] "evidence..."
      (llm edges carry an evidence quote; other edges just the source slug).
    * Passages: for the reached pages (page:<slug> nodes), rank them by how many kept facts
      cite them, keep MAX_PAGES, and add the best BM25 chunk *from that page* for the question.
      Format passages as "[slug] text" so generate() can cite them.
    """
    qtokens = set(tokenize(question))
    eligible = []
    for u, v, data in edges:
        rel = data.get("relation", "")
        if data.get("layer") != "llm" and rel not in {"RELATED", "LINKS_TO", "MENTIONS"}:
            continue
        eligible.append((_edge_score(data, qtokens, g, u, v), u, v, data))
    eligible.sort(key=lambda row: (-row[0], row[1], row[2], row[3].get("relation", "")))
    chosen = eligible[:MAX_FACTS]
    fact_lines: list[str] = []
    page_counts: dict[str, int] = {}
    for _, u, v, data in chosen:
        source = str(data.get("source", ""))
        evidence = str(data.get("evidence", ""))
        fact_lines.append(f"{_label(g, u)} -[{data.get('relation')}]-> {_label(g, v)}"
                          f"  [{source or 'graph'}]" + (f' "{evidence}"' if evidence else ""))
        if source and f"page:{source}" in g:
            page_counts[source] = page_counts.get(source, 0) + 1
        for node in (u, v):
            if node.startswith("page:"):
                slug = node[5:]
                page_counts[slug] = page_counts.get(slug, 0) + 1
    passage_slugs = sorted(page_counts, key=lambda slug: (-page_counts[slug], slug))[:MAX_PAGES]
    best_chunk: dict[str, dict] = {}
    retriever = get_retriever()
    chunks_by_page: dict[str, list[int]] = {}
    for i, chunk in enumerate(retriever.chunks):
        if chunk["slug"] in passage_slugs:
            chunks_by_page.setdefault(chunk["slug"], []).append(i)
    bm_scores = retriever.bm25.scores(tokenize(question))
    query_vector = None
    if retriever.vectors is not None:
        from .retriever import _embed
        query_vector = _embed([question])[0]
    for slug in passage_slugs:
        candidates = chunks_by_page.get(slug, [])
        if not candidates:
            continue
        bm_rank = sorted((i for i in candidates if bm_scores[i] > 0),
                         key=lambda i: (-bm_scores[i], i))
        if query_vector is not None:
            dense_rank = sorted(candidates,
                                key=lambda i: (-float(retriever.vectors[i] @ query_vector), i))
            ranked = [i for i, _ in rrf([bm_rank, dense_rank])]
        else:
            ranked = bm_rank
        if ranked:
            best_chunk[slug] = retriever.chunks[ranked[0]]
    sections = []
    if fact_lines:
        sections.append("Graph facts:\n" + "\n".join(fact_lines))
    passages = [f"[{slug}] {best_chunk[slug]['text']}" for slug in passage_slugs if slug in best_chunk]
    if passages:
        sections.append("Source passages:\n" + "\n\n".join(passages))
    return "\n\n".join(sections), [s for s in passage_slugs if s in best_chunk]


# --------------------------------------------------------------------------- answer
def answer(question: str, hops: int = 2, hybrid: bool = False) -> dict:
    """GraphRAG answer. hybrid=True also appends the flat-RAG top-4 chunks (graph + text)."""
    g = graph()
    start = seeds(question, g)
    nodes, edges = expand(g, start, hops)
    context, pages = textualize(g, question, nodes, edges)
    if hybrid:
        extra = [c for c in get_retriever().search(question, 4) if c["slug"] not in pages]
        context += "\n\n" + "\n\n".join(f"[{c['slug']}] {c['text']}" for c in extra)
        pages += list(dict.fromkeys(c["slug"] for c in extra))
    return {"answer": generate(question, context), "pages": pages, "seeds": start[:10],
            "subgraph": {"nodes": len(nodes), "edges": len(edges)},
            "context_tokens": llm.approx_tokens(context)}


def related(entity: str, g=None) -> list[str]:
    """Every semantic (llm-layer) edge touching an entity, for exploration in class."""
    g = g or graph()
    key = canon(entity)
    nodes = [n for n, d in g.nodes(data=True) if canon(d.get("label", "")) == key]
    out = []
    for n in nodes:
        for u, v, d in list(g.out_edges(n, data=True)) + list(g.in_edges(n, data=True)):
            if d.get("layer") == "llm":
                out.append(f"{_label(g, u)} -[{d['relation']}]-> {_label(g, v)}  [{d['source']}]")
    return sorted(set(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--related")
    ap.add_argument("--hybrid", action="store_true")
    args = ap.parse_args()
    if args.related:
        print("\n".join(related(args.related)) or "(no semantic edges: did you build with the LLM layer?)")
    else:
        q = " ".join(args.question) or "Can I use the 3D view together with map mode?"
        out = answer(q, hybrid=args.hybrid)
        print(out["answer"], "\n\npages:", ", ".join(out["pages"]))
        print("seeds:", out["seeds"], "| subgraph:", out["subgraph"])
