"""Orquestador de IA local multi-agente y guardrails (v3.2)."""

from app.services.ai.evaluation import (
    BenchmarkCase,
    Claim,
    evaluate_benchmark,
    precision_recall_f1,
)
from app.services.ai.guardrails import (
    AIAgentOrchestrator,
    BudgetExceeded,
    InjectionAssessment,
    OrchestratorResult,
    OrchestratorStatus,
    RateLimiter,
    ToolCall,
    ToolNotAllowed,
    detect_prompt_injection,
    sanitize_document,
    validate_against_schema,
)
from app.services.ai.profiles import (
    AgentProfile,
    ProfileRegistry,
    default_profiles,
)
from app.services.ai.providers import (
    EchoProvider,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    OllamaProvider,
    OpenAICompatibleProvider,
    ProviderUnavailable,
    provider_from_env,
)

__all__ = [
    "AIAgentOrchestrator",
    "AgentProfile",
    "BenchmarkCase",
    "BudgetExceeded",
    "Claim",
    "EchoProvider",
    "InjectionAssessment",
    "LLMProvider",
    "LLMRequest",
    "LLMResponse",
    "OllamaProvider",
    "OpenAICompatibleProvider",
    "OrchestratorResult",
    "OrchestratorStatus",
    "ProfileRegistry",
    "ProviderUnavailable",
    "RateLimiter",
    "ToolCall",
    "ToolNotAllowed",
    "default_profiles",
    "detect_prompt_injection",
    "evaluate_benchmark",
    "precision_recall_f1",
    "provider_from_env",
    "sanitize_document",
    "validate_against_schema",
]
