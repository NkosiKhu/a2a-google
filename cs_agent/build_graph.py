"""Build a GraphQLite knowledge graph from the Rho-Bank KB.

Structural graph (no LLM needed): every KB document is linked to the Product it
describes (parsed from the title prefix "<Product>: <topic>") and every Product
to its Category (parsed from the document filename). Document content is stored
on the node so one Cypher query can return all docs for a product/category.

Schema
  (:Product   {name})
  (:Category  {name})
  (:Document  {id, title, content})
  (:Document)-[:DESCRIBES]->(:Product)
  (:Product)-[:IN_CATEGORY]->(:Category)

Run at image build: `python build_graph.py` -> /app/kb/kb_graph.db
"""

import json
import re
from pathlib import Path

KB_DIR = Path(__file__).parent / "kb"
DOCS_DIR = KB_DIR / "documents"
GRAPH_PATH = KB_DIR / "kb_graph.db"

# Most specific first — substrings tested against the filename.
CATEGORY_RULES = [
    ("business_credit", "Business Credit Cards"),
    ("business_savings", "Business Savings Accounts"),
    ("business_checking", "Business Checking Accounts"),
    ("business", "Business Banking"),
    ("credit_card", "Credit Cards"),
    ("savings_account", "Savings Accounts"),
    ("checking_account", "Checking Accounts"),
    ("buy_now_pay_later", "Buy Now Pay Later"),
    ("bnpl", "Buy Now Pay Later"),
    ("subscription", "Subscriptions"),
    ("everyone_pay", "Everyone Pay"),
    ("bank_account", "Bank Accounts"),
]


def categorize(filename: str) -> str:
    name = filename.lower()
    for needle, cat in CATEGORY_RULES:
        if needle in name:
            return cat
    return "Other"


def product_of(title: str, doc_id: str) -> str:
    """Product = title text before the first ':'; fall back to the doc id stem."""
    if title and ":" in title:
        head = title.split(":", 1)[0].strip()
        if head:
            return head
    # fallback: middle of the filename, title-cased
    stem = re.sub(r"^doc_", "", doc_id)
    stem = re.sub(r"_\d+$", "", stem)
    return stem.replace("_", " ").title()


def main() -> None:
    from graphqlite import Graph

    if GRAPH_PATH.exists():
        GRAPH_PATH.unlink()
    g = Graph(str(GRAPH_PATH))

    docs = sorted(DOCS_DIR.glob("*.json"))
    products, categories, prod_cat = set(), set(), set()
    n_docs = 0
    for path in docs:
        try:
            d = json.loads(path.read_text())
        except Exception:
            continue
        doc_id = d.get("id") or path.stem
        title = d.get("title", "")
        content = d.get("content", "")
        product = product_of(title, doc_id)
        category = categorize(path.name)

        g.upsert_node(doc_id, {"title": title, "content": content}, label="Document")
        if product not in products:
            g.upsert_node(f"product::{product}", {"name": product}, label="Product")
            products.add(product)
        if category not in categories:
            g.upsert_node(f"category::{category}", {"name": category}, label="Category")
            categories.add(category)
        g.upsert_edge(doc_id, f"product::{product}", {}, rel_type="DESCRIBES")
        if (product, category) not in prod_cat:
            g.upsert_edge(
                f"product::{product}", f"category::{category}", {}, rel_type="IN_CATEGORY"
            )
            prod_cat.add((product, category))
        n_docs += 1

    print(
        f"[build_graph] {n_docs} documents, {len(products)} products, "
        f"{len(categories)} categories -> {GRAPH_PATH}"
    )


if __name__ == "__main__":
    main()
