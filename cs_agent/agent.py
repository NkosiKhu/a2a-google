"""Rho-Bank customer service agent: policy + env tools + KB search (RAG)."""

import os
from pathlib import Path

from google.adk.agents import LlmAgent

from env_toolset import EnvApiToolset
from rag_tools import kb_search_bm25, kb_search_vector

# Knowledge-graph tools are additive: if graphqlite or the prebuilt graph is
# unavailable, the agent still runs with BM25 + vector search.
_graph_tools = []
try:
    from graph_tools import kb_graph_query, kb_list_products

    _graph_tools = [kb_graph_query, kb_list_products]
except Exception as _e:  # pragma: no cover
    print(f"[cs_agent] knowledge-graph tools disabled: {_e}")

MODEL = os.environ.get("MODEL", "gemini-3.5-flash")
POLICY_PATH = Path(os.environ.get("KB_POLICY_PATH", "/app/kb/policy.md"))

RAG_GUIDANCE = """

## Knowledge Base Access

You do NOT have the knowledge base inlined. Before answering policy questions
or performing scenario-specific procedures, search the knowledge base:
- kb_search_bm25(query): keyword search.
- kb_search_vector(query): semantic search for natural-language questions.

Search before you act; procedures, eligibility rules, internal tool names,
and scenario-specific guidance all live in the knowledge base. If a search
comes up empty, rephrase and try again before telling the customer you can't
find the information.

### Knowledge graph (relationships between products)
- kb_list_products(category): list products, optionally within one category
  (e.g. "Credit Cards", "Savings Accounts", "Subscriptions"). Use this for
  "what do you offer" and comparison questions so you don't miss an option.
- kb_graph_query(cypher): run read-only Cypher over the product graph.
  Schema: (:Document {id,title,content})-[:DESCRIBES]->(:Product)-[:IN_CATEGORY]->(:Category).
  e.g. to read every doc about one product:
  "MATCH (d:Document)-[:DESCRIBES]->(p:Product {name:'Gold Rewards Card'}) RETURN d.title, d.content"
  Prefer the graph to enumerate/compare products and gather all of a product's
  documents; use kb_search_vector/kb_search_bm25 for free-text lookups.

## Tool Usage Guidelines

### give_discoverable_user_tool
When giving a discoverable tool to the user, ONLY pass the tool_name parameter.
Do NOT include an arguments parameter with placeholder values like "<transaction_id>".
The user will provide their own arguments when they call the tool.

### Dispute Resolution
Only dispute transactions that the customer explicitly identifies as problematic.
Do not proactively dispute additional transactions you discover during investigation
unless the customer confirms they are also disputed.
"""

root_agent = LlmAgent(
    name="cs_agent",
    model=MODEL,
    instruction=POLICY_PATH.read_text() + RAG_GUIDANCE,
    tools=[EnvApiToolset(), kb_search_bm25, kb_search_vector, *_graph_tools],
)
