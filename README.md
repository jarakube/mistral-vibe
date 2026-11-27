# Mistral Vibe

[![PyPI Version](https://img.shields.io/pypi/v/mistral-vibe)](https://pypi.org/project/mistral-vibe)
[![Python Version](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/downloads/release/python-3120/)
[![CI Status](https://github.com/mistralai/mistral-vibe/actions/workflows/ci.yml/badge.svg)](https://github.com/mistralai/mistral-vibe/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/mistralai/mistral-vibe)](https://github.com/mistralai/mistral-vibe/blob/main/LICENSE)

```
██████████████████░░
██████████████████░░
████  ██████  ████░░
████    ██    ████░░
████          ████░░
████  ██  ██  ████░░
██      ██      ██░░
██████████████████░░
██████████████████░░
```

Mistral Vibe is an open-source coding agent for your terminal. Describe what you want, and it reads your code, edits files and runs commands, asking before it does anything risky.

**Read the [documentation](https://docs.mistral.ai/vibe/code/overview) to learn more.**

## Get started

Install Vibe on macOS or Linux:

```bash
curl -LsSf https://mistral.ai/vibe/install.sh | bash
```

On Windows, install [uv](https://docs.astral.sh/uv/) first:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then, in a new terminal:

```powershell
uv tool install --python 3.14 mistral-vibe
```

If you already use uv, `uv tool install --python 3.14 mistral-vibe` works on any platform.

Once installed, run `vibe` in your project and sign in with your Mistral account or an API key. Type `/help` to see every command.

### Use Mistral with another coding agent

Vibe can expose its configured Mistral provider through an OpenAI-compatible
endpoint. Start the gateway in a terminal:

```bash
vibe-mistral-gateway
```

It reads Vibe's existing configuration and listens on `http://127.0.0.1:7777`
by default. In your coding agent, set the OpenAI-compatible API base URL to
`http://127.0.0.1:7777/v1`, use your Mistral API key as the API key, and select
a model available to your configured Mistral provider. The gateway supports
`/chat/completions` (including streaming) and `/models`.

Use `--host` and `--port` to change the listening address. The default is
localhost; binding to another interface makes the gateway reachable from that
network and requires clients to present the Mistral API key.

<details>
<summary>Install troubleshooting</summary>

If a new terminal says `vibe` is not found, run `uv tool update-shell` and open a new terminal.

`--python 3.14` keeps uv off Python versions some of Vibe's dependencies don't ship wheels for yet, such as 3.15. uv downloads Python 3.14 if you don't have it. If an existing install hangs or fails while upgrading, the install is likely running on such a Python version; reinstall it on 3.14 with `uv tool install --force --python 3.14 mistral-vibe`.

Vibe needs a GIL-enabled build of Python 3.12 or later. If uv still picks a free-threaded (no-GIL) Python and the install fails, use the GIL build of Python 3.14:

```bash
uv python install cpython-3.14
uv tool install --python cpython-3.14+gil mistral-vibe
```

</details>

## Documentation

- [Work with the CLI](https://docs.mistral.ai/vibe/code/cli/work-with-cli)
- [Configuration](https://docs.mistral.ai/vibe/code/cli/configuration)
- [Commands and shortcuts](https://docs.mistral.ai/vibe/code/cli/commands-shortcuts)
- [Safety, approvals and permissions](https://docs.mistral.ai/vibe/code/safety-approvals-permissions)
- [Use Vibe in other IDEs](https://docs.mistral.ai/vibe/code/use-vibe-in-other-ides)
- [Programmatic mode, managed shell tools and proxy setup](https://github.com/mistralai/mistral-vibe/blob/main/docs/README.md)
- [Changelog](https://github.com/mistralai/mistral-vibe/blob/main/CHANGELOG.md)

## Feedback

Bug reports and feature requests are welcome; we do not accept pull requests. See [CONTRIBUTING](https://github.com/mistralai/mistral-vibe/blob/main/CONTRIBUTING.md).

## Data collection and usage

Use of Vibe is subject to our [Privacy Policy](https://legal.mistral.ai/terms/privacy-policy). Set `enable_telemetry = false` in `config.toml` to turn off telemetry and crash reporting.

## License

Copyright 2025 Mistral AI. Licensed under the [Apache License, Version 2.0](https://github.com/mistralai/mistral-vibe/blob/main/LICENSE).
