"""Bounded optimization context assembly for model prompts."""

from __future__ import annotations

import re


def _append_section(
    output: list[str],
    label: str,
    value: str,
    remaining: int,
    warnings: list[str],
    warning_label: str,
) -> int:
    section_prefix = f"{label}:\n"
    if remaining <= 0:
        if value:
            warnings.append(f"{warning_label} truncated because context limit was reached.")
        return remaining
    available = remaining - len(section_prefix)
    if available <= 0:
        warnings.append(f"{warning_label} truncated because context limit was reached.")
        return remaining
    if len(value) > available:
        marker = "\n[truncated]"
        value = value[: max(0, available - len(marker))] + marker[:available]
        warnings.append(f"{warning_label} truncated to fit the context limit.")
    section = section_prefix + value
    output.append(section)
    return remaining - len(section) - 1


def build_optimization_context(
    schema_ddl: str,
    indexes: list[str],
    dialect: str,
    explain: str,
    max_chars: int = 4000,
    warnings: list[str] | None = None,
    sql: str = "",
) -> str:
    """Build a deduplicated, bounded context string and append any warnings."""
    messages = warnings if warnings is not None else []
    if max_chars < 1:
        messages.append("Context limit must be positive; using one character.")
        max_chars = 1

    schema = (schema_ddl or "").strip()
    if not schema:
        schema = "[Schema unavailable]"
        messages.append("Schema is empty; model context is incomplete.")
    elif sql:
        referenced = {
            match.group(1).strip('"`[]').lower()
            for match in re.finditer(r'\b(?:FROM|JOIN)\s+([\w.`\[\]"]+)', sql, re.I)
        }
        if referenced:
            # Keep matching CREATE TABLE declarations first when the schema must be shortened.
            declarations = re.findall(r"CREATE\s+TABLE\b.*?;", schema, flags=re.I | re.S)
            matching = [item for item in declarations if any(re.search(rf"\b{re.escape(name)}\b", item, re.I) for name in referenced)]
            if matching and len(schema) > max_chars:
                remainder = [item for item in declarations if item not in matching]
                schema = "\n".join(matching + remainder)

    deduplicated_indexes: list[str] = []
    seen: set[str] = set()
    for index in indexes or []:
        value = str(index).strip()
        key = value.casefold()
        if not value or key in seen:
            if value:
                messages.append(f"Duplicate index removed: {value}")
            continue
        seen.add(key)
        deduplicated_indexes.append(value)

    sections: list[str] = []
    remaining = max_chars
    remaining = _append_section(sections, "Dialect", (dialect or "generic").strip().lower() or "generic", remaining, messages, "Dialect")
    remaining = _append_section(sections, "Schema", schema, remaining, messages, "Schema")
    if deduplicated_indexes:
        remaining = _append_section(sections, "Indexes", "\n".join(deduplicated_indexes), remaining, messages, "Indexes")
    else:
        remaining = _append_section(sections, "Indexes", "[none provided]", remaining, messages, "Indexes")
    explain_text = (explain or "").strip()
    if explain_text:
        if re.match(r"(?is)^\s*EXPLAIN\s+unavailable\b", explain_text):
            messages.append("Explain placeholder omitted; provide a real execution plan for model context.")
        else:
            _append_section(sections, "Explain", explain_text, remaining, messages, "Explain")
    return "\n".join(sections)[:max_chars]
