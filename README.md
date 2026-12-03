# ShopEase Customer Support Automation

AI customer support for one signed-in ShopEase account. A LangGraph supervisor routes each message to an order, refund, knowledge, or ticket agent. The same tools are also exposed as an MCP server for Cursor and other clients.

Refund tools only check eligibility. They never approve or pay a refund. The model cannot choose a customer id.

## Layout

| Path | Role |
| --- | --- |
| `api/` | FastAPI chat API and document upload routes |
| `agents/` | Supervisor and specialist agents |
| `graph/` | LangGraph workflow |
| `tools/` | Order, refund, knowledge, and ticket tools |
| `guardrails/` | Input, output, tool, and rate-limit checks |
| `mcp_server/` | MCP server that wraps those tools |
| `rag/` | Embeddings, Qdrant index, and policy documents |
| `memory/` | Chat history |
| `database/` | MySQL and Redis clients |
| `frontend/` | Chat UI served by the API |
| `tests/` | Pytest suite |

## Guardrails

Checks run before the model, inside tools, and on the reply that is shown or stored.

- **Input.** Rejects empty or oversized messages, control characters, prompt-injection phrasing, secret and database exfiltration, and any customer id other than the session account.
- **Tools.** Order ids must look like `ORD1001`. Ticket subject, description, and priority are length- and value-checked. The customer id comes from session state or `MCP_CUSTOMER_ID`, not from the model.
- **Output.** Redacts API keys, JWTs, card numbers that pass the Luhn check, configured secrets, and local filesystem paths. Hides `customer_id`. Rewrites claims that a refund was approved or paid.
- **Rate limit.** 30 messages per session in a rolling minute.

## MCP server

`.cursor/mcp.json` starts the server over stdio with the project virtualenv. The bound account is `MCP_CUSTOMER_ID` (default `2`). Tool arguments cannot switch accounts.

Tools:

- `get_order_status_tool` — status for an order owned by this customer
- `check_refund_eligibility_tool` — lookup only; does not approve or pay
- `search_company_knowledge_tool` — search uploaded policies and FAQs
- `create_support_ticket_tool` — open a ticket; does not change orders or refunds

Run it yourself:

```powershell
$env:MCP_CUSTOMER_ID = "2"
.\myworld\Scripts\python.exe -m mcp_server
```

Optional HTTP listener (localhost only):

```powershell
.\myworld\Scripts\python.exe -m mcp_server --transport streamable-http --host 127.0.0.1 --port 8001
```

## Setup

Python 3.12+ and the existing `myworld` virtualenv. Copy `.env` and set at least:

| Variable | Purpose |
| --- | --- |
| `GROQ_API_KEY` | Chat model key |
| `NVIDIA_API_KEY` | Free NVIDIA embeddings key from https://build.nvidia.com/settings |
| `EMBEDDING_MODEL_NAME` | Defaults to `nvidia/nemotron-3.5-embed-1b` (2048 dimensions) |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` | Orders and tickets |
| `DEFAULT_CUSTOMER_ID` | Account used by the CLI and API default |
| `MCP_CUSTOMER_ID` | Account bound to the MCP process |
| `QDRANT_MODE` | `local` (embedded) or `server` |
| `REDIS_MODE` | `local`, `server`, or `auto` |

Do not commit `.env`.

Knowledge search uses NVIDIA's free `nvidia/nemotron-3.5-embed-1b` model through `https://integrate.api.nvidia.com/v1`. Documents are embedded as passages and questions as queries. Reindex after this change so Qdrant is rebuilt at 2048 dimensions:

```powershell
.\myworld\Scripts\python.exe -m rag.index_documents
```

## Run

API and UI:

```powershell
.\myworld\Scripts\python.exe -m uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000`. Health check: `GET /health`. Chat: `POST /api/v1/chat`.

Terminal chat:

```powershell
.\myworld\Scripts\python.exe main.py
```

Type `exit` to stop.

## Tests

```powershell
.\myworld\Scripts\python.exe -m pytest tests
```

Guardrail and MCP coverage lives in `tests/test_guardrails.py` and `tests/test_mcp_server.py`.
