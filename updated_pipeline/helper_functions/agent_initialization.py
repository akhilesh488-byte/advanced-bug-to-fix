import os
from typing import Any
from pydantic import BaseModel, Field
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI


# Runtime registry storing verified, unbound BaseChatModel instances
AGENT_REGISTRY: dict[str, BaseChatModel] = {}


class ModelSpec(BaseModel):
    """Flexible model configuration supporting any cloud provider, aggregator, or local server."""
    model: str | None = None          # e.g. "google_genai:gemini-2.5-pro", "anthropic:claude-sonnet-4-6", "ollama:qwen2.5-coder"
    base_url: str | None = None       # e.g. "https://openrouter.ai/api/v1" or "http://localhost:11434/v1"
    api_key: str | None = None        # Optional explicit key; falls back to standard provider env vars
    temperature: float = 0.0
    extra_kwargs: dict[str, Any] = Field(default_factory=dict)


AgentConfigInput = BaseChatModel | ModelSpec | str | None


def _extract_dedup_key(llm: BaseChatModel) -> tuple[str, str, str]:
    """Build a hashable (endpoint_or_class, api_key, model_name) tuple for ANY provider."""
    model_name = (
        getattr(llm, "model_name", None)
        or getattr(llm, "model", None)
        or "custom_model"
    )
    endpoint = (
        getattr(llm, "openai_api_base", None)
        or getattr(llm, "base_url", None)
        or type(llm).__name__
    )

    # Dynamically find any provider-specific key field (openai_api_key, anthropic_api_key, groq_api_key, etc.)
    key_str = "env_or_local"
    for attr_name in dir(llm):
        if attr_name == "api_key" or attr_name.endswith("_api_key"):
            val = getattr(llm, attr_name, None)
            if val is not None:
                key_str = (
                    val.get_secret_value()
                    if hasattr(val, "get_secret_value")
                    else str(val)
                )
                break

    return (str(endpoint), key_str, str(model_name))


def resolve_single_llm(
    spec: AgentConfigInput,
    fallback: AgentConfigInput,
    env_prefix: str,
) -> tuple[BaseChatModel, tuple[str, str, str], str]:
    """Resolve a single agent's LLM from explicit args, fallback config, or .env variables."""
    target = spec if spec is not None else fallback

    # Case 1: User passed an already-instantiated LangChain BaseChatModel
    if isinstance(target, BaseChatModel):
        dedup_key = _extract_dedup_key(target)
        return target, dedup_key, dedup_key[2]

    # Case 2: User passed a plain model string (e.g. "anthropic:claude-sonnet-4-6")
    if isinstance(target, str):
        target = ModelSpec(model=target)

    # Case 3: Read from environment variables (AGENT1_*, AGENT2_*, AGENT3_*, or DEFAULT_*)
    if target is None:
        model_name = os.getenv(f"{env_prefix}_MODEL") or os.getenv("DEFAULT_MODEL")
        if not model_name:
            raise ValueError(
                f"Missing model configuration: set {env_prefix}_MODEL or DEFAULT_MODEL."
            )
        target = ModelSpec(
            model=model_name,
            base_url=os.getenv(f"{env_prefix}_BASE_URL") or os.getenv("DEFAULT_BASE_URL"),
            api_key=os.getenv(f"{env_prefix}_API_KEY") or os.getenv("DEFAULT_API_KEY"),
        )

    if not target.model:
        raise ValueError(f"Model name cannot be empty for {env_prefix}.")

    # Case 4: Custom OpenAI-compatible endpoint (OpenRouter, vLLM, LM Studio, Groq, etc.)
    if target.base_url:
        resolved_key = target.api_key or os.getenv("OPENAI_API_KEY") or "not-needed"
        llm = ChatOpenAI(
            model=target.model,
            base_url=target.base_url,
            api_key=resolved_key,
            temperature=target.temperature,
            **target.extra_kwargs,
        )
        dedup_key = (target.base_url.rstrip("/"), resolved_key, target.model)
        return llm, dedup_key, target.model

    # Case 5: Standard LangChain universal initializer ("provider:model" or bare model name)
    init_kwargs: dict[str, Any] = {
        "temperature": target.temperature,
        **target.extra_kwargs,
    }
    if target.api_key:
        init_kwargs["api_key"] = target.api_key

    llm = init_chat_model(target.model, **init_kwargs)
    dedup_key = _extract_dedup_key(llm)
    if target.api_key:
        dedup_key = (dedup_key[0], target.api_key, dedup_key[2])

    return llm, dedup_key, target.model


def initialize_and_verify_agents(
    *,
    agent1: AgentConfigInput = None,
    agent2: AgentConfigInput = None,
    agent3: AgentConfigInput = None,
    default: AgentConfigInput = None,
) -> dict[str, str]:
    """Preflight gate: resolves all 3 LLMs, pings each unique (endpoint, key, model) once,
    and stores the unbound BaseChatModel instances in AGENT_REGISTRY.

    Returns:
        Serializable dict of resolved model names: {"agent1": ..., "agent2": ..., "agent3": ...}
    """
    resolved = {
        "agent1": resolve_single_llm(agent1, default, "AGENT1"),
        "agent2": resolve_single_llm(agent2, default, "AGENT2"),
        "agent3": resolve_single_llm(agent3, default, "AGENT3"),
    }

    # Deduplicate health-check pings so identical (endpoint, api_key, model) pairs are tested once
    verified_keys: set[tuple[str, str, str]] = set()
    for role, (llm, dedup_key, display_name) in resolved.items():
        if dedup_key in verified_keys:
            continue

        try:
            llm.invoke([HumanMessage(content="Reply with OK")])
            verified_keys.add(dedup_key)
        except Exception as e:
            raise RuntimeError(
                f"LLM preflight verification failed for {role} ({display_name}): {e}"
            ) from e

    # Store verified, unbound models so each agent sub-graph can bind its own tools
    for role, (llm, _, _) in resolved.items():
        AGENT_REGISTRY[role] = llm

    return {
        "agent1": resolved["agent1"][2],
        "agent2": resolved["agent2"][2],
        "agent3": resolved["agent3"][2],
    }