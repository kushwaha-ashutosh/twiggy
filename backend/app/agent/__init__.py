"""Minimal read-only Genie integration used by the internal smoke flow."""

from app.agent.basic_genie import BasicGenieResult, run_basic_genie

__all__ = ["BasicGenieResult", "run_basic_genie"]
