# 0022 Mistral API Compatibility Gateway

## Decision

Vibe's Mistral provider integration is the reference implementation for a
standalone, OpenAI-compatible gateway that lets other coding agents use
Mistral through Vibe's provider setup. The gateway accepts chat-completions
requests and calls the Mistral API. It does not host Vibe sessions or execute
tools; the requesting coding agent retains those responsibilities.

The gateway is a separate opt-in service and API surface. It must not become a
new route in the Vibe app server or a direct API path for Vibe clients. It loads
the standard Vibe configuration, including the configured Mistral provider,
credential source, API base, timeout and TLS trust setting; it introduces no
gateway-specific configuration. Vibe's own session completions continue
through the Runtime provider adapter and the Session API boundaries in
[0002](0002-core-engine-and-delivery-surfaces.md) and
[0020](0020-runtime-access-through-the-session-api.md).

The gateway contract is `POST /v1/chat/completions` with OpenAI Chat
Completions request and response shapes, including streaming SSE. Its
compatibility target is the subset exercised by coding agents: model, messages
(including image content), sampling and token limits, tool definitions and
tool choice, finish reasons, usage, and standard error responses. Unsupported
fields must be ignored only where the OpenAI contract permits; otherwise the
gateway returns a clear client error. Advertised models must be available
through `GET /v1/models` or documented as configured model aliases.

The gateway preserves these provider behaviors from Vibe's current adapter:

- **Credential ownership.** The gateway resolves the Mistral API key through
  the configured provider's existing Vibe credential resolver and uses that
  same key both to authenticate callers and to authorize upstream requests.
  No second gateway secret is required. Credentials must never be logged or
  returned in errors.
- **Transport.** The gateway creates an async HTTP client for a completion,
  using an explicit TLS trust policy, proxy support, keepalive options,
  configured timeouts and stream stall handling. SDK retries are disabled so
  gateway retry behavior is the only retry layer.
- **Request mapping.** The gateway validates the top-level JSON object and
  required model field, then forwards the OpenAI chat-completions body to
  Mistral without translating Runtime session types. This includes tools,
  images and supported reasoning settings. Provider-specific limits are
  returned as upstream errors; the gateway does not silently truncate caller
  input.
- **Streaming and completion.** Streaming emits OpenAI Chat Completions SSE
  chunks and the `[DONE]` terminator; non-streaming returns the same logical
  completion in one response. Both paths map text, tool calls, finish reason
  and usage consistently.
- **Failures and observability.** The gateway maps provider failures to
  OpenAI-style error objects and HTTP statuses, captures
  `mistral-correlation-id` for logs/diagnostics, and logs only non-secret
  request metadata. It performs no automatic retries: replaying a request
  after a streaming response has begun could duplicate output or tool calls.

## Rationale

Other coding agents commonly accept an OpenAI-compatible endpoint and API key.
A small gateway lets them use Mistral without embedding Mistral-specific
authentication and request handling in each agent. Keeping it separate from
Vibe's session host avoids turning its session/runtime APIs into a generic
proxy and lets the gateway be deployed independently.

The existing Runtime adapter remains the reference for Mistral transport
requirements and provider edge cases. The gateway forwards the public
OpenAI-compatible request shape directly and does not import Runtime session
machinery. Keeping translation out of this HTTP service keeps the proxy thin
and its OpenAI contract independently testable.

## Agent Guidance

- Keep Vibe session completions in the Runtime adapter; the gateway handles
  standalone HTTP requests only.
- Load provider, credential, timeout and TLS settings through Vibe's standard
  config orchestrator; do not add gateway-specific environment settings.
- Use the resolved Mistral API key for both gateway authentication and
  upstream authorization; do not introduce a second required secret.
- Keep request forwarding independent of Vibe session types, app-server state
  and Runtime lifecycle.
- Preserve OpenAI-compatible streaming and non-streaming behavior, tool calls,
  error shapes, TLS policy, timeout handling and correlation diagnostics.
- Do not retry a request after returning any response data to the caller.
- Treat the gateway as a network service: bind and deployment defaults must
  prevent unintended public exposure, and request limits must bound resource
  use.
- When changing either the gateway contract or Mistral mapping, update this ADR
  and keep compatibility coverage for representative coding-agent requests.

## Flag To User When

- A proposed gateway change adds Vibe session/runtime behavior or routes Vibe
  client completions through the gateway.
- The gateway would expose credentials through logs, errors or an
  unauthenticated network interface.
- The selected SDK cannot support the gateway's TLS, timeout, streaming or
  retry requirements.
- The OpenAI compatibility target requires behavior that conflicts with
  Mistral's API or Vibe's existing provider semantics.
