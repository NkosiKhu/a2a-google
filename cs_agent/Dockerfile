FROM python:3.12-slim

WORKDIR /app
COPY cs_agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY cs_agent/ .
COPY kb/ ./kb/

# Build the knowledge graph at image build (no LLM/network needed). Non-fatal:
# if graphqlite can't build the graph, the agent still runs with BM25 + vector.
RUN python build_graph.py || echo "[warn] graph build skipped"

EXPOSE 9002
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "9002"]
