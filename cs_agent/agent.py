"""Rho-Bank customer service agent: policy + env tools + KB search (RAG)."""

import os
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from env_toolset import EnvApiToolset
from rag_tools import kb_search_bm25, kb_search_vector

MODEL = os.environ.get("MODEL", "google/gemini-3.5-flash")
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

_model_kwargs: dict = {"model": MODEL}
if MODEL.startswith("openrouter/"):
    _model_kwargs["api_key"] = os.environ.get("OPENROUTER_API_KEY")
    _model_kwargs["api_base"] = "https://openrouter.ai/api/v1"
    # gemini-3.5-flash on OpenRouter has mandatory reasoning; "low" effort cuts
    # reasoning tokens ~60% and keeps turns well under the 300s per-turn budget.
    # (OpenRouter's native `reasoning` object via extra_body — the OpenAI-style
    # `reasoning_effort` param is rejected by litellm for this model.)
    _model_kwargs["extra_body"] = {"reasoning": {"effort": "low"}}

root_agent = LlmAgent(
    name="cs_agent",
    model=LiteLlm(**_model_kwargs),
    instruction=POLICY_PATH.read_text() + RAG_GUIDANCE,
    tools=[EnvApiToolset(), kb_search_bm25, kb_search_vector],
)
