"""Hermes LCM Plugin — Lossless Context Management.

Replaces the built-in ContextCompressor with a DAG-based context engine
that persists every message and provides structured retrieval tools.

Based on the LCM paper by Ehrlich & Blackman (Voltropy PBC, Feb 2026).
"""

import logging
import os

logger = logging.getLogger(__name__)


def _env_flag_enabled(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def register(ctx):
    """Plugin entry point — register the LCM context engine."""
    from .config import LCMConfig
    from .engine import LCMEngine

    config = LCMConfig.from_env()

    # Resolve hermes_home for profile-scoped storage
    hermes_home = ""
    try:
        from hermes_cli.config import get_hermes_home
        hermes_home = str(get_hermes_home())
    except Exception:
        import os
        hermes_home = os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))

    engine = LCMEngine(config=config, hermes_home=hermes_home)

    # Register as the context engine (replaces ContextCompressor)
    ctx.register_context_engine(engine)

    # Register the 7 LCM tools so the agent can invoke them at runtime.
    # Without this, plugin.yaml's provides_tools is metadata-only and the
    # tools never appear in hermes tools list or the model's tool surface.
    from . import schemas
    from . import tools as tools_module

    _LCM_TOOLS = [
        ("lcm_grep", schemas.LCM_GREP, tools_module.lcm_grep),
        ("lcm_load_session", schemas.LCM_LOAD_SESSION, tools_module.lcm_load_session),
        ("lcm_describe", schemas.LCM_DESCRIBE, tools_module.lcm_describe),
        ("lcm_expand", schemas.LCM_EXPAND, tools_module.lcm_expand),
        ("lcm_expand_query", schemas.LCM_EXPAND_QUERY, tools_module.lcm_expand_query),
        ("lcm_status", schemas.LCM_STATUS, tools_module.lcm_status),
        ("lcm_doctor", schemas.LCM_DOCTOR, tools_module.lcm_doctor),
    ]

    def _make_handler(h, eng):
        def _wrapper(args, **kw):
            kw["engine"] = eng
            return h(args, **kw)
        return _wrapper

    for name, schema, handler in _LCM_TOOLS:
        ctx.register_tool(
            name=name,
            toolset="lcm",
            schema=schema,
            handler=_make_handler(handler, engine),
        )
        logger.debug("Registered LCM tool: %s", name)

    register_command = getattr(ctx, "register_command", None)
    slash_enabled = _env_flag_enabled("LCM_ENABLE_SLASH_COMMAND", default=False)
    if callable(register_command) and slash_enabled:
        from .command import handle_lcm_command

        register_command(
            "lcm",
            lambda raw_args: handle_lcm_command(raw_args, engine),
            description="LCM status and diagnostics",
        )
    elif callable(register_command):
        logger.info("LCM slash command registration disabled (set LCM_ENABLE_SLASH_COMMAND=1 to enable /lcm)")
    else:
        logger.info("LCM slash command registration unavailable on this Hermes host; continuing without /lcm")

    logger.info("LCM plugin loaded — lossless context management active")
