from __future__ import annotations

import re
import time
from typing import Any

from .candidate_ranker import rank_candidates
from .context_builder import build_optimization_context
from .contracts import CONTRACT_VERSION, SqlOptimizationRequest, SqlOptimizationResponse
from .dialects import dialect_instruction, dialect_sql_warnings
from .model_manager import LazyModelManager, ModelUnavailableError
from .validators import clean_sql


def _clause(sql: str, keyword: str, stops: tuple[str, ...]) -> str:
    normalized = re.sub(r"\s+", " ", sql or "").strip().upper()
    stop_pattern = "|".join(re.escape(value) for value in stops)
    match = re.search(rf"\b{re.escape(keyword)}\b\s+(.*?)(?=\b(?:{stop_pattern})\b|$)", normalized, re.I)
    return match.group(1).strip() if match else ""


def _optimization_type(original: str, candidate: str, evidence: list[dict[str, Any]]) -> str:
    codes = {str(item.get("diagnosisCode") or item.get("diagnosis_code") or "") for item in evidence}
    if any("INDEX" in code or "SCAN" in code for code in codes):
        return "INDEX"
    if "SELECT_STAR" in codes:
        return "PROJECTION"
    if any(code in codes for code in {"FILESORT", "TEMP_TABLE", "DEEP_PAGINATION"}):
        return "QUERY_REWRITE"
    if _clause(original, "WHERE", ("GROUP BY", "ORDER BY", "LIMIT", "OFFSET")) != _clause(candidate, "WHERE", ("GROUP BY", "ORDER BY", "LIMIT", "OFFSET")):
        return "QUERY_REWRITE"
    return "GENERAL"


def _risk(evidence: list[dict[str, Any]]) -> str:
    levels = {str(item.get("level", "")).upper() for item in evidence}
    if "CRITICAL" in levels:
        return "HIGH"
    if "HIGH" in levels:
        return "HIGH"
    if "MEDIUM" in levels:
        return "MEDIUM"
    return "LOW"


class QwenSqlOptimizationEngine:
    def __init__(self, model_manager: LazyModelManager | None = None) -> None:
        self.models = model_manager or LazyModelManager()

    def optimize(self, request: SqlOptimizationRequest) -> SqlOptimizationResponse:
        started = time.perf_counter()
        original = clean_sql(request.sql)
        if not original:
            raise ValueError("SQL 不能为空")
        dialect_note, dialect_warning = dialect_instruction(request.dialect)
        context_warnings: list[str] = []
        context = build_optimization_context(
            request.schema_ddl,
            request.indexes,
            request.dialect,
            request.explain,
            max_chars=5000,
            warnings=context_warnings,
            sql=original,
        )
        prompt = (
            "You are a MySQL SQL optimization model. Return exactly one read-only SQL statement and nothing else.\n"
            "Do not use Markdown or explanations. Preserve every table, output column, filter, join, grouping, "
            "ordering, LIMIT and OFFSET. If no safe semantics-preserving rewrite applies, return the Original SQL unchanged.\n"
            f"Dialect rules: {dialect_note}\n"
            f"Database context:\n{context}\n"
            f"Confirmed rule evidence:\n{request.evidence}\n"
            f"Constraints: {request.constraints}\n"
            f"Original SQL:\n{original if original.endswith(';') else original + ';'}"
        )
        raw, model = self.models.infer("optimize", prompt, request.max_tokens)
        candidates = raw if isinstance(raw, list) else [raw]
        try:
            ranked = rank_candidates(
                candidates,
                schema_ddl=request.schema_ddl,
                dialect=request.dialect,
                constraints=request.constraints,
                original_sql=original,
                task="optimize",
            )
        except ValueError as exc:
            raise ModelUnavailableError(
                f"模型未返回通过校验的只读 SQL：{exc}",
                code="candidate_rejected",
                stage="candidate_validation",
            ) from exc
        selected = ranked[0]
        warnings = list(selected.validation.warnings)
        warnings.extend(context_warnings)
        if dialect_warning:
            warnings.append(dialect_warning)
        warnings.extend(dialect_sql_warnings(selected.sql, request.dialect))
        candidate = selected.sql
        same = re.sub(r"\s+", " ", candidate).strip().upper() == re.sub(r"\s+", " ", original).strip().upper()
        summary = "未发现安全的 SQL 改写" if same else "根据执行计划和规则证据生成候选 SQL"
        index_suggestion = ""
        if any("INDEX" in str(item.get("diagnosisCode", "")) for item in request.evidence):
            index_suggestion = "请结合表结构和基数，在低峰窗口评估覆盖过滤条件的组合索引；本建议不会自动执行。"
        confidence = min(0.98, max(0.35, 0.55 + min(len(request.evidence), 4) * 0.08 + (0.08 if not same else 0)))
        return SqlOptimizationResponse(
            contract_version=CONTRACT_VERSION,
            request_id=request.request_id,
            model_code=request.model_code,
            model_version=model,
            summary=summary,
            optimization_type=_optimization_type(original, candidate, request.evidence),
            candidate_sql=candidate,
            index_suggestion=index_suggestion,
            risk=_risk(request.evidence),
            reasoning="模型输入仅包含 SQL、执行计划和规则证据；候选结果必须经过人工确认。",
            confidence=round(confidence, 4),
            validation=selected.validation.to_dict(),
            warnings=warnings,
            raw_output=str(raw),
        )
