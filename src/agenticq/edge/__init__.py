"""agenticq's edge service.

agenticq's tools, qsp and the plan/receipt chain stay in q. This process does what q is poor at:
it answers HTTP and the browser's websocket, serves MCP with the official SDK, signs people in
(bound user, SSO proxy header, OIDC bearer token or a users file), runs the agent loop, and sends
model requests with timeouts that always fire. It reaches agenticq over kdb IPC, as one of
agenticq's `edges` logins, and agenticq answers each request by deferred response (-30!), so a
slow query blocks no one.
"""

from .. import __version__  # noqa: F401
