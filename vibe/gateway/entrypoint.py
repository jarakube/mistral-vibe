from __future__ import annotations

import argparse
import asyncio

import uvicorn

from vibe.core.config import load_dotenv_values
from vibe.core.config.default_orchestrator import build_default_orchestrator
from vibe.core.config.harness_files import init_harness_files_manager
from vibe.core.paths import bootstrap_vibe_home
from vibe.gateway.server import GatewaySettings, create_app


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Expose Mistral chat completions through an OpenAI-compatible API"
    )
    parser.add_argument(
        "--host", default="127.0.0.1", help="Address to bind (default: 127.0.0.1)"
    )
    parser.add_argument(
        "--port", type=int, default=7777, help="Port to bind (default: 7777)"
    )
    args = parser.parse_args()
    bootstrap_vibe_home()
    init_harness_files_manager("user", "project")
    load_dotenv_values()
    config = asyncio.run(build_default_orchestrator())
    settings = GatewaySettings.from_config(config.config)
    uvicorn.run(create_app(settings), host=args.host, port=args.port)
