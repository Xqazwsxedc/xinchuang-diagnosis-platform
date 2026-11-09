from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


CONTRACT_VERSION = "sql-optimization-1.0"


@dataclass
class ValidationResult:
    syntax_valid: bool
    read_only: bool
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "syntax_valid": self.syntax_valid,
            "read_only": self.read_only,
            "warnings": list(self.warnings),
        }


@dataclass
class SqlOptimizationRequest:
    contract_version: str = CONTRACT_VERSION
    request_id: str = ""
    model_code: str = "Qwen/Qwen2.5-Coder-3B-Instruct"
    dialect: str = "mysql"
    schema_ddl: str = ""
    indexes: list[str] = field(default_factory=list)
    sql: str = ""
    explain: str = ""
    evidence: list[dict[str, Any]] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    optimization_context: dict[str, Any] = field(default_factory=dict)
    max_tokens: int = 768


@dataclass
class SqlOptimizationResponse:
    contract_version: str
    request_id: str
    model_code: str
    model_version: str
    summary: str
    optimization_type: str
    candidate_sql: str
    index_suggestion: str
    risk: str
    reasoning: str
    confidence: float
    validation: dict[str, Any]
    required_params: list[str] = field(default_factory=list)
    model_status: str = "SUCCESS"
    warnings: list[str] = field(default_factory=list)
    raw_output: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "contractVersion": self.contract_version,
            "requestId": self.request_id,
            "modelCode": self.model_code,
            "modelVersion": self.model_version,
            "summary": self.summary,
            "optimizationType": self.optimization_type,
            "candidateSql": self.candidate_sql,
            "indexSuggestion": self.index_suggestion,
            "risk": self.risk,
            "reasoning": self.reasoning,
            "confidence": self.confidence,
            "requiredParams": self.required_params,
            "validation": self.validation,
            "modelStatus": self.model_status,
            "warnings": self.warnings,
            "rawOutput": self.raw_output,
        }
