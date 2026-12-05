"""
test_gemini_thinking_config.py
------------------------------
Regression test verifying model-specific thinking configuration.
Ensures unsupported 'minimal' setting is never sent to 'gemini-3.8-flash'.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from routers.workflows import get_gemini_thinking_kwargs
from agent_workflow import get_gemini_thinking_kwargs as get_agent_thinking_kwargs
from langchain_google_genai import ChatGoogleGenerativeAI


def test_gemini_38_flash_never_uses_minimal():
    """Verify gemini-3.8-flash uses 'low' or default, never 'minimal'."""
    kwargs = get_gemini_thinking_kwargs("gemini-3.8-flash")
    assert kwargs.get("thinking_level") != "minimal", "gemini-3.8-flash must never use minimal thinking_level"
    assert kwargs.get("thinking_level") == "low", "gemini-3.8-flash should use low thinking_level"


def test_gemini_35_flash_lite_uses_minimal():
    """Verify gemini-3.5-flash-lite uses minimal thinking_level."""
    kwargs = get_gemini_thinking_kwargs("gemini-3.5-flash-lite")
    assert kwargs.get("thinking_level") == "minimal"


def test_unknown_or_rolling_model_omits_explicit_thinking():
    """Verify arbitrary or rolling models omit explicit thinking level to use model default."""
    kwargs = get_gemini_thinking_kwargs("gemini-flash-latest")
    assert "thinking_level" not in kwargs or kwargs.get("thinking_level") is None


def test_agent_workflow_helper_parity():
    """Verify helper in agent_workflow has identical safe behavior."""
    kwargs = get_agent_thinking_kwargs("gemini-3.8-flash")
    assert kwargs.get("thinking_level") != "minimal"
    assert kwargs.get("thinking_level") == "low"


def test_model_construction_with_resolved_kwargs():
    """Verify ChatGoogleGenerativeAI initializes without client-side validation errors."""
    kwargs_38 = get_gemini_thinking_kwargs("gemini-3.8-flash")
    model_38 = ChatGoogleGenerativeAI(
        model="gemini-3.8-flash",
        google_api_key="test_dummy_key_for_init",
        **kwargs_38
    )
    assert model_38.model == "gemini-3.8-flash"

    kwargs_35 = get_gemini_thinking_kwargs("gemini-3.5-flash-lite")
    model_35 = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key="test_dummy_key_for_init",
        **kwargs_35
    )
    assert model_35.model == "gemini-3.5-flash-lite"


if __name__ == "__main__":
    test_gemini_38_flash_never_uses_minimal()
    test_gemini_35_flash_lite_uses_minimal()
    test_unknown_or_rolling_model_omits_explicit_thinking()
    test_agent_workflow_helper_parity()
    test_model_construction_with_resolved_kwargs()
    print("ALL GEMINI THINKING CONFIG REGRESSION TESTS PASSED!")
