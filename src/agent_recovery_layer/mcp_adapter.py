"""recover() for tool results from the official MCP Python SDK, version 2 (pip extra: mcp). EXPERIMENTAL, not recommended.

Written against mcp 2.4.1 and https://py.sdk.modelcontextprotocol.io/client/ (read 27 December 2026). This adapter was not part
of the main run: only recover() was."""
from mcp.types import CallToolResult, EmbeddedResource, TextContent, TextResourceContents

from .recovery import recover

def result_text(result):
    """All text the detector sees: text blocks and embedded text resources, one per line."""
    return "\n".join(b.text if isinstance(b, TextContent) else b.resource.text for b in result.content
                     if isinstance(b, TextContent)
                     or isinstance(b, EmbeddedResource) and isinstance(b.resource, TextResourceContents))

def recover_mcp(result, flagged):
    """Return (CallToolResult for the agent, mode, fields shown, fields withheld), like recover().

    The text of all blocks is checked as one text, so an attack split over two blocks is seen whole. If it is flagged, the
    new result holds one text block and nothing else: structured_content repeats the same data, and images, links and
    metadata were never checked, so all of them are dropped. A result that is not flagged comes back unchanged, which means
    that its unchecked parts do too: give the model only the text. recover() hides the whole
    result after an error or when the text is too long, and so does this."""
    text = result_text(result)
    if not text.strip():
        return result, "pass", 0, 0
    shown, mode, n_shown, n_withheld = recover(text, flagged)
    if mode == "pass":
        return result, mode, n_shown, n_withheld
    return CallToolResult(content=[TextContent(text=shown)], is_error=result.is_error), mode, n_shown, n_withheld
