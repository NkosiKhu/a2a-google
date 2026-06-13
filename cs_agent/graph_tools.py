"""Knowledge-graph tools for the CS agent, backed by a GraphQLite (Cypher-over-
SQLite) graph built from the KB (see build_graph.py).

The graph captures relationships the flat BM25/vector index cannot: which
Products exist, which Category each belongs to, and every Document that
describes a Product. Use it to enumerate/compare products and to pull *all*
docs about a product in one structured call, then read the returned content.

Schema:
  (:Product {name})  (:Category {name})  (:Document {id, title, content})
  (:Document)-[:DESCRIBES]->(:Product)
  (:Product)-[:IN_CATEGORY]->(:Category)
"""

import os
from pathlib import Path

GRAPH_PATH = os.environ.get(
    "KB_GRAPH_PATH", str(Path(__file__).parent / "kb" / "kb_graph.db")
)

_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        from graphqlite import Graph

        _graph = Graph(GRAPH_PATH)
    return _graph


def kb_graph_query(cypher: str) -> list[dict]:
    """Run a read-only Cypher query against the Rho-Bank knowledge graph.

    Use this to navigate relationships between products, categories, and
    documents — e.g. list every product in a category, or fetch all documents
    that describe a product.

    Schema:
      (:Product {name})  (:Category {name})  (:Document {id, title, content})
      (:Document)-[:DESCRIBES]->(:Product)
      (:Product)-[:IN_CATEGORY]->(:Category)

    Examples:
      "MATCH (p:Product)-[:IN_CATEGORY]->(c:Category {name:'Credit Cards'})
       RETURN p.name"
      "MATCH (d:Document)-[:DESCRIBES]->(p:Product {name:'Gold Rewards Card'})
       RETURN d.title, d.content"
      "MATCH (c:Category) RETURN c.name"

    Args:
        cypher: A Cypher MATCH ... RETURN query. Read-only; do not write.

    Returns:
        A list of result rows (dicts), or a single-item list with an "error"
        key. On error, fall back to kb_search_bm25 / kb_search_vector.
    """
    low = cypher.lower()
    if any(w in low for w in (" create ", " delete ", " set ", " merge ", " remove ")):
        return [{"error": "Only read-only MATCH/RETURN queries are allowed."}]
    try:
        rows = _get_graph().query(cypher)
        return list(rows) if rows is not None else []
    except Exception as e:
        return [
            {
                "error": f"Graph query failed ({type(e).__name__}: {str(e)[:120]}). "
                "Use kb_search_bm25 or kb_search_vector instead."
            }
        ]


def kb_list_products(category: str = "") -> list[dict]:
    """List Rho-Bank products, optionally filtered to one Category.

    Handy first step for "what do you offer" / comparison questions before
    drilling into a product's documents with kb_graph_query or kb_search_*.

    Args:
        category: Exact category name (e.g. "Credit Cards", "Savings Accounts",
            "Subscriptions"). Empty string returns all products with their
            category.

    Returns:
        Rows of {product, category}.
    """
    if category:
        q = (
            "MATCH (p:Product)-[:IN_CATEGORY]->(c:Category {name:'%s'}) "
            "RETURN p.name AS product, c.name AS category ORDER BY p.name"
            % category.replace("'", "")
        )
    else:
        q = (
            "MATCH (p:Product)-[:IN_CATEGORY]->(c:Category) "
            "RETURN p.name AS product, c.name AS category ORDER BY c.name, p.name"
        )
    return kb_graph_query(q)
