"""数据库方言边界声明与只告警语法检查。

该模块不会把一个数据库的专有 SQL 静默改写成另一个数据库的 SQL。
"""

import re

SUPPORTED_DIALECTS = {
    "generic": "通用 SQL，避免厂商专有语法。",
    "mysql": "MySQL 8.0，日期函数和标识符按 MySQL 语法。",
    "postgresql": "PostgreSQL 15，优先使用 PostgreSQL 日期和类型语法。",
    "kingbasees": "KingbaseES，兼容 PostgreSQL 风格但需人工确认国产数据库差异。",
    "dm": "达梦 DM，避免未确认的 MySQL 专有函数，结果需在 DM 环境 EXPLAIN。",
    "gaussdb": "GaussDB，优先 PostgreSQL/分布式兼容语法，结果需在 GaussDB 环境 EXPLAIN。",
}


# ``supported`` means the engine may generate the construct as documented;
# ``conditional`` requires target-database review; ``unsupported`` is not
# emitted by the generator.  These are policy boundaries, not execution proof.
DIALECT_CAPABILITIES = {
    "mysql": {
        "date_functions": {"supported": ["CURRENT_DATE", "DATE_FORMAT", "DATE_ADD"], "conditional": ["TIMESTAMPDIFF"], "unsupported": ["DATE_TRUNC"]},
        "pagination": {"supported": ["LIMIT", "OFFSET"], "conditional": ["LIMIT offset,count"], "unsupported": ["FETCH FIRST"]},
        "identifiers": {"supported": ["backtick quoted identifiers"], "conditional": ["ANSI_QUOTES"], "unsupported": ["square bracket identifiers"]},
        "type_conversion": {"supported": ["CAST", "CONVERT"], "conditional": ["JSON_TABLE"], "unsupported": [":: cast"]},
        "explain": {"supported": ["EXPLAIN", "EXPLAIN FORMAT=JSON"], "conditional": ["EXPLAIN ANALYZE"], "unsupported": ["PostgreSQL BUFFERS fields"]},
    },
    "postgresql": {
        "date_functions": {"supported": ["CURRENT_DATE", "DATE_TRUNC", "DATE_PART"], "conditional": ["AGE"], "unsupported": ["DATE_FORMAT"]},
        "pagination": {"supported": ["LIMIT", "OFFSET", "FETCH FIRST"], "conditional": ["FETCH WITH TIES"], "unsupported": ["LIMIT offset,count"]},
        "identifiers": {"supported": ["double quoted identifiers"], "conditional": ["case sensitive quoted names"], "unsupported": ["backtick quoted identifiers"]},
        "type_conversion": {"supported": ["CAST", ":: cast", "to_date"], "conditional": ["to_timestamp"], "unsupported": ["CONVERT(expr, type)"]},
        "explain": {"supported": ["EXPLAIN", "EXPLAIN ANALYZE", "BUFFERS"], "conditional": ["FORMAT JSON"], "unsupported": ["MySQL rows examined"]},
    },
    "dm": {
        "date_functions": {"supported": ["CURRENT_DATE", "ADD_MONTHS"], "conditional": ["TO_DATE", "DATE_FORMAT compatibility"], "unsupported": ["unverified vendor extensions"]},
        "pagination": {"supported": ["FETCH FIRST", "OFFSET"], "conditional": ["ROWNUM pagination"], "unsupported": ["LIMIT"]},
        "identifiers": {"supported": ["double quoted identifiers"], "conditional": ["unquoted uppercase names"], "unsupported": ["backtick quoted identifiers"]},
        "type_conversion": {"supported": ["CAST", "TO_DATE"], "conditional": ["CONVERT"], "unsupported": [":: cast"]},
        "explain": {"supported": ["EXPLAIN", "EXPLAIN PLAN"], "conditional": ["DM plan table fields"], "unsupported": ["MySQL JSON explain fields"]},
    },
    "kingbasees": {
        "date_functions": {"supported": ["CURRENT_DATE", "DATE_TRUNC", "DATE_PART"], "conditional": ["Oracle compatibility functions"], "unsupported": ["DATE_FORMAT"]},
        "pagination": {"supported": ["LIMIT", "OFFSET", "FETCH FIRST"], "conditional": ["compatibility mode pagination"], "unsupported": ["LIMIT offset,count"]},
        "identifiers": {"supported": ["double quoted identifiers"], "conditional": ["case sensitive quoted names"], "unsupported": ["backtick quoted identifiers"]},
        "type_conversion": {"supported": ["CAST", ":: cast"], "conditional": ["Oracle TO_DATE variants"], "unsupported": ["CONVERT(expr, type)"]},
        "explain": {"supported": ["EXPLAIN", "EXPLAIN ANALYZE"], "conditional": ["compatibility mode plan fields"], "unsupported": ["MySQL FORMAT=JSON"]},
    },
    "gaussdb": {
        "date_functions": {"supported": ["CURRENT_DATE", "DATE_TRUNC", "DATE_PART"], "conditional": ["distributed timestamp functions"], "unsupported": ["DATE_FORMAT"]},
        "pagination": {"supported": ["LIMIT", "OFFSET", "FETCH FIRST"], "conditional": ["distributed query pagination"], "unsupported": ["LIMIT offset,count"]},
        "identifiers": {"supported": ["double quoted identifiers"], "conditional": ["reserved word quoting"], "unsupported": ["backtick quoted identifiers"]},
        "type_conversion": {"supported": ["CAST", ":: cast"], "conditional": ["compatibility mode conversions"], "unsupported": ["CONVERT(expr, type)"]},
        "explain": {"supported": ["EXPLAIN", "EXPLAIN ANALYZE"], "conditional": ["distributed plan fields"], "unsupported": ["MySQL FORMAT=JSON"]},
    },
}


_VENDOR_PATTERNS = (
    ("mysql", re.compile(r"\bDATE_FORMAT\s*\(|\bIFNULL\s*\(|\bLIMIT\s+\d+\s*,\s*\d+|`[^`]+`" , re.I)),
    ("postgresql", re.compile(r"\bDATE_TRUNC\s*\(|::\s*[a-z_][a-z0-9_]*|\bILIKE\b", re.I)),
    ("oracle-like", re.compile(r"\bROWNUM\b|\bNVL\s*\(|\bADD_MONTHS\s*\(", re.I)),
)


def dialect_sql_warnings(sql: str, dialect: str) -> list[str]:
    """Return warnings for recognizable vendor syntax; never rewrite ``sql``."""
    target = (dialect or "generic").strip().lower()
    warnings = []
    for vendor, pattern in _VENDOR_PATTERNS:
        if vendor == target:
            continue
        if pattern.search(sql or ""):
            warnings.append(
                f"检测到疑似 {vendor} 专有语法，目标方言为 {target or 'generic'}；未自动转换，请人工复核。"
            )
    return warnings


def dialect_instruction(dialect: str) -> tuple[str, str | None]:
    value = (dialect or "generic").strip().lower()
    instruction = SUPPORTED_DIALECTS.get(value)
    if instruction:
        return instruction, None
    return SUPPORTED_DIALECTS["generic"], f"未识别方言 {dialect!r}，已按 generic SQL 处理。"
