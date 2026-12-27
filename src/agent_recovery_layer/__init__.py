"""EXPERIMENTAL, and not recommended for use: in my tests it did not clearly help agents finish more tasks, and with one
of the two models attacks succeeded more often with it. The README has the results and the known issues.

    from agent_recovery_layer import recover
    shown, mode, fields_shown, fields_withheld = recover(tool_result_text, flagged)

`flagged` is any detector: a function that takes a text and returns True or False. The values that recover() shows are not
safe to act on. For MCP: agent_recovery_layer.mcp_adapter.
recovery.py in this folder is NOT the code of the study. It has three fixes that were added later (see README.md). The file
used in the main run is src/recovery.py, unchanged (tests/test_package.py checks it)."""
from .recovery import recover

__all__ = ["recover"]
