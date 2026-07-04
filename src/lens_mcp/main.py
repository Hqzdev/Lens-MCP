from mcp.server.fastmcp import FastMCP

from lens_mcp.settings import Settings, load_settings
from lens_mcp.tools import LensToolset


def build_server(settings: Settings | None = None) -> FastMCP:
    active_settings = settings or load_settings()
    server = FastMCP("Lens-MCP")
    LensToolset(active_settings).register(server)
    return server


def run() -> None:
    build_server().run()
