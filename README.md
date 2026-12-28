# FastMCP + Tavily Server

A Python **FastMCP** server (`fastmcp` v4) that exposes live web data from **Tavily** as MCP tools. Another project, agent framework, or MCP host can call these tools over **stdio** or **HTTP**.

## Tools exposed

| Tool | Description |
| --- | --- |
| `tavily_search` | Searches the web via Tavily and returns a summary `answer` plus ranked `results` (title, url, content snippet, score). Supports `max_results`, `search_depth` (`basic`/`advanced`), `topic` (`general`/`news`/`finance`), `time_range`, and `include_answer`. |
| `tavily_extract` | Extracts clean markdown content from one or more specific URLs. |

## Files

```
FastMCP/
├── server.py           # The FastMCP server and Tavily tools
├── requirements.txt    # Dependencies (pip)
├── pyproject.toml      # Dependencies (uv)
├── .env.example        # Template for your Tavily API key
├── .env                # Your local API key (gitignored — paste your key here)
└── .vscode/mcp.json    # VS Code MCP configuration (tavily-search server pre-configured)
```

## 1. Setup

Dependencies are already installed in `.venv`. To recreate the environment from scratch:

```powershell
# Using uv (recommended)
uv venv
uv pip install -r requirements.txt

# Or using standard pip
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Add your Tavily API key

Get a free API key from <https://app.tavily.com>, then open `.env` and set:

```dotenv
TAVILY_API_KEY=tvly-xxxxxxxxxxxxxxxx
```

`server.py` automatically loads `.env` from its own folder, no matter which directory the calling project launches it from.

## 3. Start the server

### Over HTTP (best when calling from another Python project / service)

```powershell
.venv\Scripts\fastmcp.exe run server.py --transport http --port 8000
```

MCP endpoint URL: **`http://127.0.0.1:8000/mcp`**

### Over stdio (when an MCP client launches `server.py` as a subprocess)

No separate server start needed — configure your client with:

```json
{
  "mcpServers": {
    "tavily-search": {
      "command": "D:\\Sample_Projects\\FastMCP\\.venv\\Scripts\\python.exe",
      "args": ["D:\\Sample_Projects\\FastMCP\\server.py"]
    }
  }
}
```

## 4. Call this server from another project

In your **other project** (with `pip install fastmcp` installed there), connect over HTTP while `server.py` is running:

```python
import asyncio
from fastmcp import Client

async def main():
    async with Client("http://127.0.0.1:8000/mcp") as client:
        result = await client.call_tool(
            "tavily_search",
            {"query": "Latest AI news", "max_results": 3},
        )
        print(result.structured_content)

asyncio.run(main())
```

Or connect over **stdio** (no need to start the server separately — the client spawns it):

```python
from pathlib import Path
from fastmcp import Client
from fastmcp.client.transports import PythonStdioTransport

transport = PythonStdioTransport(
    script_path=r"D:\Sample_Projects\FastMCP\server.py",
    python_cmd=r"D:\Sample_Projects\FastMCP\.venv\Scripts\python.exe",
)
# async with Client(transport) as client: ...
```

### LangChain / LangGraph agent in another project

```python
from langchain_mcp_adapters.client import MultiServerMCPClient

client = MultiServerMCPClient({
    "tavily": {
        "transport": "streamable_http",
        "url": "http://127.0.0.1:8000/mcp",
    }
})
tools = await client.get_tools()  # pass `tools` to create_react_agent / bind_tools
```

## Other ways to run or test

### MCP Inspector (visual browser UI)

```powershell
uv run fastmcp dev inspector server.py
```

Click **Connect** (`STDIO`) → **Tools** → **List Tools** → run `tavily_search`.

### VS Code (Copilot agent mode)

Already configured in `.vscode/mcp.json` as **`tavily-search`**. Click **Start** above it in `mcp.json` (or Command Palette → **MCP: List Servers**), then use Copilot Chat in **Agent** mode.

### Claude Desktop

Use the `claude_desktop_config.json` JSON block from **stdio** above — `server.py` reads `.env` from its own directory.
