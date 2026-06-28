"""LangGraph ReAct agent setup."""

from __future__ import annotations

import logging

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import ToolNode, create_react_agent

from agent.langchain_tools import ALL_TOOLS
from agent.system_prompt import ENHANCE_QUERY_PROMPT, SYSTEM_PROMPT
from config import config

logger = logging.getLogger("automation-agent.react")


def create_model():
    """Create LLM based on available API keys (NVIDIA > Google > OpenAI)."""
    if config.nvidia_api_key:
        from langchain_openai import ChatOpenAI

        logger.info("Configured with: NVIDIA %s", config.nvidia_model)
        return ChatOpenAI(
            model=config.nvidia_model,
            api_key=config.nvidia_api_key,
            base_url=config.nvidia_base_url,
            temperature=config.nvidia_temperature,
            top_p=config.nvidia_top_p,
            max_tokens=config.nvidia_max_tokens,
            request_timeout=60,
        )

    if config.google_api_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        logger.info("Configured with: Google Gemini")
        return ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=config.google_api_key,
            temperature=0,
        )

    if config.openai_api_key:
        from langchain_openai import ChatOpenAI

        logger.info("Configured with: OpenAI %s", config.openai_model)
        return ChatOpenAI(
            model=config.openai_model,
            api_key=config.openai_api_key,
            temperature=0,
        )

    raise RuntimeError(
        "No supported model API key found. Set one of:\n"
        "  NVIDIA_API_KEY  (NVIDIA NIM API)\n"
        "  GOOGLE_API_KEY  (Gemini)\n"
        "  OPENAI_API_KEY  (GPT models)"
    )


def create_agent(model):
    """Build the LangGraph ReAct agent with memory checkpointing."""
    checkpointer = MemorySaver()
    tool_node = ToolNode(ALL_TOOLS, handle_tool_errors=True)
    return create_react_agent(
        model,
        tool_node,
        prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )


async def enhance_query(query: str, model) -> str:
    """Rewrite user input into a concise actionable task."""
    response = await model.ainvoke(
        [
            SystemMessage(content=ENHANCE_QUERY_PROMPT),
            HumanMessage(content=query),
        ]
    )
    content = response.content
    if isinstance(content, list):
        content = " ".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        )
    return str(content).strip()
