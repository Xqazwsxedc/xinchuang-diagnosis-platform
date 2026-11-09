"""静态候选 SQL 清洗、校验和排序。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from .dialects import dialect_sql_warnings
from .validators import clean_sql, validate_sql


@dataclass
class RankedCandidate:
    sql: str
    score: int
    reasons: list[str]
    validation: Any
    source_index: int = 0

    def to_summary(self, index: int) -> dict[str, Any]:
        return {
            "index": index,
            "score": self.score,
            "reasons": list(self.reasons),
            "validation": self.validation.to_dict(),
        }


_TABLE_RE = re.compile(r"\b(?:FROM|JOIN|UPDATE|INTO|TABLE)\s+([\w.\"`]+)", re.I)
_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_SQL_START_RE = re.compile(r"\b(SELECT|WITH|EXPLAIN|SHOW|DESCRIBE|DESC)\b", re.I)
_PARSER_DIALECTS = {
    "mysql": "mysql",
    "postgresql": "postgres",
    "kingbasees": "postgres",
    "gaussdb": "postgres",
    "dm": None,
}


def _structure_violations(original_sql: str, candidate_sql: str, dialect: str = "generic") -> list[str]:
    original = (original_sql or "").upper()
    candidate = (candidate_sql or "").upper()
    violations: list[str] = []
    required_clauses = (("JOIN", "JOIN 结构"), ("WHERE", "WHERE 过滤"), ("GROUP BY", "GROUP BY 聚合"), ("ORDER BY", "ORDER BY 排序"), ("LIMIT", "LIMIT 分页"), ("OFFSET", "OFFSET 分页"))
    for marker, label in required_clauses:
        if re.search(rf"\b{re.escape(marker)}\b", original) and not re.search(rf"\b{re.escape(marker)}\b", candidate):
            violations.append(label)
    if "HAVING" in original and "HAVING" not in candidate and "WHERE" not in candidate:
        violations.append("HAVING 聚合过滤")

    original_tables = {name.strip('"`[]').lower().rsplit(".", 1)[-1] for name in _TABLE_RE.findall(original_sql or "")}
    candidate_tables = {name.strip('"`[]').lower().rsplit(".", 1)[-1] for name in _TABLE_RE.findall(candidate_sql or "")}
    missing_tables = original_tables - candidate_tables
    if missing_tables:
        violations.append("表引用 " + ", ".join(sorted(missing_tables)))

    def projection_count(sql: str) -> int:
        match = re.search(r"\bSELECT\s+(.*?)\s+FROM\b", sql or "", re.I | re.S)
        if not match or match.group(1).strip() == "*":
            return 0
        depth = 0
        count = 1
        for char in match.group(1):
            if char == "(":
                depth += 1
            elif char == ")":
                depth = max(0, depth - 1)
            elif char == "," and depth == 0:
                count += 1
        return count

    original_projection = projection_count(original_sql)
    candidate_projection = projection_count(candidate_sql)
    if original_projection and candidate_projection and candidate_projection < original_projection:
        violations.append("输出列数量")

    parser_dialect = _PARSER_DIALECTS.get((dialect or "generic").lower())
    try:
        original_ast = sqlglot.parse_one(original_sql, read=parser_dialect)
        candidate_ast = sqlglot.parse_one(candidate_sql, read=parser_dialect)
    except (SqlglotError, ValueError):
        return violations

    if type(original_ast) is not type(candidate_ast):
        violations.append("查询结构")
    else:
        labels = {
            "expressions": "输出列",
            "from_": "FROM 表来源",
            "joins": "JOIN 结构",
            "where": "WHERE 过滤条件",
            "group": "GROUP BY 聚合",
            "having": "HAVING 聚合过滤",
            "order": "ORDER BY 排序",
            "limit": "LIMIT 分页值",
            "offset": "OFFSET 分页值",
        }
        for key in original_ast.args.keys() | candidate_ast.args.keys():
            original_value = _semantic_signature(original_ast.args.get(key), parser_dialect)
            candidate_value = _semantic_signature(candidate_ast.args.get(key), parser_dialect)
            if original_value != candidate_value:
                violations.append(labels.get(key, "SQL 结构 " + key))
    return violations


def _semantic_signature(value: Any, dialect: str | None) -> Any:
    if isinstance(value, exp.Expression):
        return value.sql(dialect=dialect)
    if isinstance(value, (list, tuple)):
        return tuple(_semantic_signature(item, dialect) for item in value)
    if isinstance(value, dict):
        return tuple(sorted((key, _semantic_signature(item, dialect)) for key, item in value.items()))
    return value


def _parse_candidate(raw: str, cleaned: str, dialect: str) -> tuple[bool, str | None]:
    text = raw or ""
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.I | re.S)
    if fenced:
        text = fenced.group(1)
    start = _SQL_START_RE.search(text)
    parse_input = text[start.start():] if start else cleaned
    try:
        expressions = sqlglot.parse(parse_input, read=_PARSER_DIALECTS.get((dialect or "generic").lower()))
    except (SqlglotError, ValueError) as exc:
        errors = getattr(exc, "errors", [])
        if errors and isinstance(errors[0], dict):
            error = errors[0]
            detail = str(error.get("description") or "SQL parser error")
            line, column = error.get("line"), error.get("col")
            if line and column:
                detail += f"（第 {line} 行第 {column} 列）"
            token = re.sub(r"\x1b\[[0-9;]*m", "", str(error.get("highlight") or ""))
            token = re.sub(r"\s+", " ", token).strip()
            if token:
                detail += f"，附近内容：{token[:40]}"
        else:
            detail = "SQL parser error"
        return False, detail[:140]
    statements = [expression for expression in expressions if expression is not None]
    if len(statements) != 1:
        return False, "Expected exactly one SQL statement"
    selects = list(statements[0].find_all(exp.Select))
    if selects and not all(select.expressions for select in selects):
        return False, "SELECT projection is empty"
    return True, None


def _parse_diagnostic(raw: str, cleaned: str, dialect: str) -> str | None:
    return _parse_candidate(raw, cleaned, dialect)[1]


def _schema_tables(schema_ddl: str) -> set[str]:
    values = set()
    for match in re.finditer(r"\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"`]+)", schema_ddl or "", re.I):
        name = match.group(1).strip('"`').lower()
        values.add(name)
        values.add(name.rsplit(".", 1)[-1])
    return values


def _constraint_tokens(constraints: Iterable[str]) -> list[str]:
    tokens: list[str] = []
    for constraint in constraints or []:
        for token in _IDENTIFIER_RE.findall(constraint or ""):
            lowered = token.lower()
            if lowered not in {"sql", "select", "must", "only", "return", "use", "and", "the"} and len(lowered) > 1:
                tokens.append(lowered)
    return list(dict.fromkeys(tokens))


_CHINESE_NUMBERS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _requested_count(question: str) -> int | None:
    match = re.search(r"(?:前\s*|top\s*)(\d+|十|[一二三四五六七八九])\s*(?:条|个|名|项|行)?", question, re.I)
    if not match:
        return None
    value = match.group(1)
    return int(value) if value.isdigit() else _CHINESE_NUMBERS.get(value)


def _generation_intent_violations(question: str, candidate_sql: str, schema_ddl: str, dialect: str) -> list[str]:
    """Check explicit temporal, ranking-column and Top-N requirements in the request."""
    violations: list[str] = []
    parser_dialect = _PARSER_DIALECTS.get((dialect or "generic").lower())
    try:
        tree = sqlglot.parse_one(candidate_sql, read=parser_dialect)
    except (SqlglotError, ValueError):
        return violations

    recent_match = re.search(r"最近\s*(\d+)\s*(天|日|周|星期|个月|月|年)", question)
    if recent_match:
        amount, unit = recent_match.groups()
        date_columns = {
            match.group(1).lower()
            for match in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s+(?:DATE|DATETIME|TIMESTAMP|TIME)\b", schema_ddl, re.I)
        }
        where = tree.find(exp.Where)
        filtered_columns = {column.name.lower() for column in where.find_all(exp.Column)} if where else set()
        where_sql = where.sql().lower() if where else ""
        unit_terms = {
            "天": ("day", "days"), "日": ("day", "days"),
            "周": ("week", "weeks"), "星期": ("week", "weeks"),
            "个月": ("month", "months"), "月": ("month", "months"),
            "年": ("year", "years"),
        }[unit]
        exact_window = re.search(rf"\b{amount}\b", where_sql) and any(term in where_sql for term in unit_terms)
        if not date_columns or not (date_columns & filtered_columns) or not exact_window:
            violations.append(f"最近 {amount} {unit} 时间过滤")

    rank_match = re.search(r"按\s*([A-Za-z_][A-Za-z0-9_]*)", question)
    if rank_match:
        requested_column = rank_match.group(1).lower()
        orders = list(tree.find_all(exp.Order))
        ordered_columns = [
            (column.name.lower(), bool(ordered.args.get("desc")))
            for order in orders
            for ordered in order.expressions
            for column in ordered.find_all(exp.Column)
        ]
        highest = bool(re.search(r"最高|最大|最多|highest|largest|most", question, re.I))
        direction_ok = any(name == requested_column and (descending or not highest) for name, descending in ordered_columns)
        if not direction_ok:
            violations.append(requested_column + (" 降序" if highest else " 排序"))

    requested_count = _requested_count(question)
    if requested_count is not None:
        limit = tree.find(exp.Limit)
        limit_value = limit.expression if limit else None
        actual_count = int(limit_value.this) if isinstance(limit_value, exp.Literal) and str(limit_value.this).isdigit() else None
        if actual_count != requested_count:
            violations.append(f"前 {requested_count} 条")
    return violations


def rank_candidates(
    candidates: Iterable[str],
    *,
    schema_ddl: str = "",
    dialect: str = "generic",
    constraints: Iterable[str] = (),
    original_sql: str = "",
    task: str = "generate",
    question: str = "",
) -> list[RankedCandidate]:
    """清洗并按静态质量分数排序候选，不生成或回退 SQL。"""
    if isinstance(candidates, str):
        candidates = [candidates]
    schema_tables = _schema_tables(schema_ddl)
    constraint_tokens = _constraint_tokens(constraints)
    seen: set[str] = set()
    ranked: list[RankedCandidate] = []
    structure_rejections: list[str] = []
    generation_rejections: list[str] = []
    syntax_diagnostics: list[str] = []
    rejection_counts = {"empty": 0, "read_only": 0, "syntax": 0}

    for source_index, raw in enumerate(candidates or []):
        cleaned = clean_sql(raw or "")
        if not cleaned:
            rejection_counts["empty"] += 1
            continue
        key = re.sub(r"\s+", " ", cleaned).strip().lower()
        if key in seen:
            continue
        seen.add(key)

        validation = validate_sql(cleaned)
        if not validation.read_only:
            rejection_counts["read_only"] += 1
            continue
        if task == "optimize" and original_sql:
            violations = _structure_violations(original_sql, cleaned, dialect)
            if violations:
                structure_rejections.extend(violations)
                continue
        parseable, parse_diagnostic = _parse_candidate(raw or "", cleaned, dialect)
        if not parseable:
            rejection_counts["syntax"] += 1
            if parse_diagnostic:
                syntax_diagnostics.append(parse_diagnostic)
            continue
        if task == "generate" and question:
            intent_violations = _generation_intent_violations(question, cleaned, schema_ddl, dialect)
            if intent_violations:
                generation_rejections.extend(intent_violations)
                continue

        score = 0
        reasons: list[str] = []
        if parseable and validation.syntax_valid:
            score += 35
            reasons.append("parseable")
        elif not parseable:
            score -= 25
            reasons.append("static_parse_warning")
        if validation.read_only:
            score += 30
            reasons.append("read_only")

        referenced = {name.strip('"`').lower() for name in _TABLE_RE.findall(cleaned)}
        if schema_tables:
            if referenced & schema_tables:
                score += 20
                reasons.append("schema_reference")
            else:
                score -= 12
                reasons.append("schema_reference_missing")

        warnings = dialect_sql_warnings(cleaned, dialect)
        if warnings:
            score -= min(15, 5 * len(warnings))
            reasons.append("dialect_warning")
        else:
            score += 8
            reasons.append("dialect_clean")

        if cleaned.endswith(";") and re.search(r"\b(FROM|SELECT|WITH)\b", cleaned, re.I):
            score += 5
            reasons.append("complete")
        else:
            score -= 5
            reasons.append("incomplete")

        if constraint_tokens:
            lowered = cleaned.lower()
            matched = sum(1 for token in constraint_tokens if token in lowered)
            if matched == len(constraint_tokens):
                score += 10
                reasons.append("prompt_constraints")
            elif matched:
                score += 3
                reasons.append("prompt_constraints_partial")
            else:
                score -= 8
                reasons.append("prompt_constraints_missing")

        candidate = RankedCandidate(cleaned, score, reasons, validation, source_index)
        ranked.append(candidate)
    if not ranked:
        reasons = []
        if generation_rejections:
            reasons.append("生成候选未满足明确需求：" + "、".join(dict.fromkeys(generation_rejections)))
        if structure_rejections:
            reasons.append("优化候选删除了原 SQL 结构：" + "、".join(dict.fromkeys(structure_rejections)))
        if rejection_counts["syntax"]:
            reasons.append(f"语法错误 {rejection_counts['syntax']} 个")
            if syntax_diagnostics:
                reasons.append("解析诊断：" + "；".join(dict.fromkeys(syntax_diagnostics[:3])))
        if rejection_counts["read_only"]:
            reasons.append(f"非只读 {rejection_counts['read_only']} 个")
        if rejection_counts["empty"]:
            reasons.append(f"空候选 {rejection_counts['empty']} 个")
        detail = "；".join(reasons) if reasons else "候选未通过静态校验"
        raise ValueError(f"未找到通过静态校验的只读 SQL 候选：{detail}。")
    ranked.sort(key=lambda item: (-item.score, item.source_index))
    return ranked

