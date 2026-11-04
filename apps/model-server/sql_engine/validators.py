import re

from .contracts import ValidationResult

_DANGEROUS = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|MERGE|CALL)\b", re.I)
_READ_ONLY = re.compile(r"^(SELECT|WITH|EXPLAIN|SHOW|DESCRIBE|DESC)\b", re.I)


def clean_sql(value: str) -> str:
    text = (value or "").strip()
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.I | re.S)
    if fenced:
        text = fenced.group(1).strip()
    else:
        text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
        text = re.sub(r"^\s*\d+[.)]\s*", "", text)
        statement = re.search(r"\b(SELECT|WITH|EXPLAIN|SHOW|DESCRIBE|DESC)\b", text, flags=re.I)
        if statement and statement.start() > 0:
            text = text[statement.start():]
        terminator = text.find(";")
        if terminator >= 0:
            text = text[: terminator + 1]
    return text.strip()


def validate_sql(value: str) -> ValidationResult:
    sql = clean_sql(value)
    warnings: list[str] = []
    if not sql:
        return ValidationResult(False, False, ["SQL 为空，请先输入或生成查询。"])

    if sql.count("(") != sql.count(")"):
        warnings.append("括号不匹配，语法可能无效。")
    if not _READ_ONLY.search(sql):
        warnings.append("仅允许只读查询，当前语句不是 SELECT/WITH 查询。")
    if _DANGEROUS.search(sql):
        warnings.append("检测到危险或写操作关键字，请人工确认后再执行。")

    syntax_valid = not any("语法" in warning for warning in warnings)
    read_only = bool(_READ_ONLY.search(sql)) and not bool(_DANGEROUS.search(sql))
    return ValidationResult(syntax_valid, read_only, warnings)
