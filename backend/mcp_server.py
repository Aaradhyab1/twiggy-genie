import platform

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel

mcp = MCPServer("Twiggy", version="0.1.0")


class HostingCheck(BaseModel):
    message: str
    python_version: str
    bearer_token_received: bool


@mcp.tool()
def hosting_check(ctx: Context) -> HostingCheck:
    """Check that the Twiggy MCP server is running."""
    authorization = (ctx.headers or {}).get("authorization", "")
    return HostingCheck(
        message="Twiggy's MCP server is running.",
        python_version=platform.python_version(),
        bearer_token_received=authorization.lower().startswith("bearer "),
    )


# Stateless: Vercel can send each request to a different instance.
# The SDK only accepts localhost as the host by default, so that check is off.
mcp_app = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
