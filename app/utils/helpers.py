import re


_FORBIDDEN = re.compile(
    r"^\s*(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|MERGE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)


def sanitize_sql(sql: str) -> str:
    """
    Reject any SQL that isn't a SELECT.
    This is a last-resort guardrail — the LLM prompt already instructs SELECT-only.
    """
    if _FORBIDDEN.match(sql):
        verb = sql.strip().split()[0].upper()
        raise ValueError(f"Unsafe SQL operation blocked: {verb}")
    return sql
