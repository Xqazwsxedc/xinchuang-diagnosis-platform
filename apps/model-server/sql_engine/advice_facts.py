"""从提供的 DDL 和执行计划提取事实，并检查模型建议的明显冲突。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


@dataclass
class AdviceFacts:
    indexes: list[str] = field(default_factory=list)
    index_names: set[str] = field(default_factory=set)
    columns: set[str] = field(default_factory=set)
    access_types: set[str] = field(default_factory=set)
    used_indexes: set[str] = field(default_factory=set)
    details: list[str] = field(default_factory=list)

    def prompt_text(self) -> str:
        return "\n".join([
            "已存在索引（禁止重复创建）：" + ("；".join(self.indexes) or "未知，不能推断不存在索引"),
            *self.details,
            "以上为预置采集样本的事实，不能当作当前数据库的实测结果。",
        ])

    def violations(self, analysis: str, recommendation: str) -> list[str]:
        issues: list[str] = []
        text = analysis + "\n" + recommendation
        if self.access_types and "ALL" not in self.access_types:
            if re.search(r"(?<!没有)(?<!不是)(?<!并非)(?<!避免)(?<!未)(?<!无)(?<!非)全表扫描", analysis):
                issues.append("样本访问方式为 " + "/".join(sorted(self.access_types)) + "，不能声称全表扫描")
        if self.used_indexes and self.access_types and "ALL" not in self.access_types:
            if re.search(r"没有使用索引|未使用索引|未命中索引|没有索引|无索引", text):
                issues.append("样本已使用索引 " + "/".join(sorted(self.used_indexes)))
        for sentence in re.split(r"[。；\n]", recommendation):
            if re.search(r"新增|新建|添加|增加|创建|建立", sentence) and re.search(r"索引|index", sentence, re.I):
                for name in sorted(self.index_names):
                    if re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", sentence, re.I):
                        issues.append("重复建议创建已存在索引 " + name)
        return issues


def build_advice_facts(schema_ddl: str, explain: str, dialect: str) -> AdviceFacts:
    facts = AdviceFacts()
    parser_dialect = "mysql" if (dialect or "").lower() == "mysql" else None
    try:
        statements = sqlglot.parse(schema_ddl or "", read=parser_dialect)
    except (SqlglotError, ValueError):
        statements = []
    for statement in statements:
        if statement is None:
            continue
        facts.columns.update(column.name for column in statement.find_all(exp.ColumnDef))
        for index in statement.find_all(exp.IndexColumnConstraint):
            facts.indexes.append(index.sql(dialect=parser_dialect))
            if index.name:
                facts.index_names.add(index.name)
        for primary in statement.find_all(exp.PrimaryKey):
            facts.indexes.append(primary.sql(dialect=parser_dialect))

    try:
        plan = json.loads(explain or "{}")
    except (ValueError, TypeError):
        plan = {}

    labels = {
        "ALL": "全表扫描",
        "RANGE": "范围扫描",
        "INDEX": "索引扫描",
        "REF": "索引等值查找",
        "EQ_REF": "唯一索引查找",
        "CONST": "常量查找",
    }

    def visit(value):
        if isinstance(value, dict):
            access = str(value.get("access_type") or "").upper()
            if access:
                facts.access_types.add(access)
                facts.details.append("访问方式：" + access + "（" + labels.get(access, access) + "）")
            if "key" in value:
                key = value.get("key")
                if key:
                    facts.used_indexes.add(str(key))
                facts.details.append("实际命中索引：" + str(key or "无"))
            for key, label in (
                ("rows_examined_per_scan", "样本扫描行数"),
                ("rows_sent", "样本返回行数"),
                ("using_filesort", "额外文件排序"),
                ("using_temporary", "临时表"),
            ):
                if key in value:
                    facts.details.append(label + "：" + str(value[key]))
            for child in value.values():
                if isinstance(child, (dict, list)):
                    visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(plan)
    return facts
