"""Agent Forensics public package API."""

__author__ = "Wellington Cristian de Almeida Santos"
__maintainer__ = "Wellington Cristian de Almeida Santos"
__license__ = "Apache-2.0"
__repository__ = "https://github.com/wcristian799/Agent-Forensics"
__linkedin__ = "https://www.linkedin.com/in/wellington-cristian-b3b7b3b2/"


from .adapters import BaseAdapter, get_adapter
from .checkpoint import create_checkpoint, restore_checkpoint
from .demo import run_demo
from .diagnosis import diagnose_trace
from .integrations import diagnosis_markdown, integration_status
from .minimize import minimize_failure
from .models import Event, TraceManifest
from .portability import pack_trace, unpack_trace
from .recorder import record_command
from .replay import replay_trace
from .sdk import context_item, decision, instrument_agent, instrument_tool, message, span, tool_call
from .version import __version__

__all__ = [
    "Event", "TraceManifest", "record_command", "replay_trace", "diagnose_trace", "minimize_failure",
    "create_checkpoint", "restore_checkpoint", "pack_trace", "unpack_trace", "BaseAdapter", "get_adapter",
    "context_item", "message", "tool_call", "decision", "span", "instrument_tool", "instrument_agent",
    "diagnosis_markdown", "integration_status", "run_demo", "__version__",
    "__author__", "__maintainer__", "__license__", "__repository__", "__linkedin__",
]
