"""Tavily検索をMCPサーバーとして公開する例。

9.2節・9.3節でアプリケーション内の関数として使ったTavily検索を、
MCP標準のツールとして公開する。stdio経由で起動され、
Claude Agent SDKに限らず任意のMCPクライアントから利用できる。
"""

import os

from mcp.server.fastmcp import FastMCP
from tavily import TavilyClient

server = FastMCP("search")


@server.tool()
def search(query: str) -> str:
    """Search the web with Tavily."""
    tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    results = tavily.search(query, search_depth="advanced", max_results=7)
    return "\n\n".join(f"{r['title']}\n{r['url']}\n{r['content']}" for r in results["results"])


if __name__ == "__main__":
    server.run()  # stdioで待ち受ける
