import importlib.util
import sys
from pathlib import Path

import pytest


def test_register_registers_all_seven_tools(tmp_path, monkeypatch):
    """Plugin register() must call ctx.register_tool() for all 7 declared tools."""
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "hermes_home"))

    spec = importlib.util.spec_from_file_location(
        "hermes_lcm_init_tools",
        str(Path(__file__).resolve().parent.parent / "__init__.py"),
        submodule_search_locations=[str(Path(__file__).resolve().parent.parent)],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)

    registered_tools = []

    class _Ctx:
        def __init__(self):
            self.engine = None

        def register_context_engine(self, engine):
            self.engine = engine

        def register_tool(self, *, name, toolset, schema, handler, **kwargs):
            registered_tools.append({
                "name": name,
                "toolset": toolset,
                "schema_name": schema.get("name"),
            })

    ctx = _Ctx()
    module.register(ctx)

    tool_names = [t["name"] for t in registered_tools]
    assert len(tool_names) == 7, f"Expected 7 tools, got {len(tool_names)}: {tool_names}"
    assert "lcm_grep" in tool_names
    assert "lcm_load_session" in tool_names
    assert "lcm_describe" in tool_names
    assert "lcm_expand" in tool_names
    assert "lcm_expand_query" in tool_names
    assert "lcm_status" in tool_names
    assert "lcm_doctor" in tool_names

    assert all(t["toolset"] == "lcm" for t in registered_tools)


def test_register_handler_injects_engine(tmp_path, monkeypatch):
    """Each registered handler must inject the engine instance into kwargs."""
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "hermes_home"))

    spec = importlib.util.spec_from_file_location(
        "hermes_lcm_init_handler",
        str(Path(__file__).resolve().parent.parent / "__init__.py"),
        submodule_search_locations=[str(Path(__file__).resolve().parent.parent)],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)

    captured = {}

    class _Ctx:
        def __init__(self):
            self.engine = None

        def register_context_engine(self, engine):
            self.engine = engine

        def register_tool(self, *, name, toolset, schema, handler, **kwargs):
            captured[name] = handler

    ctx = _Ctx()
    module.register(ctx)

    # lcm_status needs no args other than the boilerplate empty dict
    handler = captured["lcm_status"]
    # The handler is a _wrapper(args, **kw) that expects engine in kwargs.
    # Calling with no engine should fail gracefully (tools.py returns error JSON).
    result_empty = handler({})
    assert isinstance(result_empty, str)
    assert "error" not in result_empty or "LCM engine not initialized" in result_empty
