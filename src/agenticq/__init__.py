"""agenticq: governed AI analytics on kdb+, through qsp.

Three parts, one command (`agenticq`):
  di/agenticq     the q module: sessions, plan, query (scripts and checked fixes), receipts, check,
                  workspaces, learning - over kdb IPC, answered from the qsp server it points at
  agenticq.edge   this package's service: HTTP, the browser chat, MCP, sign-in, the agent loop and
                  the model gateway, reaching the q process as one of its edge logins
  agenticq.cli    `agenticq up | core | edge | doctor | test`, from one config file
"""

__version__ = "0.1.0"
