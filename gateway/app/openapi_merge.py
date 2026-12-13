"""Gộp OpenAPI của 5 service thành một tài liệu duy nhất tại Gateway (/docs).

- Bỏ /internal/* (không lộ ra ngoài), /health, /ready.
- Chỉ giữ các đường dẫn Gateway thực sự chuyển tiếp (có trong danh sách trắng).
- Schema trùng tên nhưng khác nội dung được đổi tên theo service để không đè nhau.
- Thêm bearerAuth cho các route cần đăng nhập để bấm Authorize rồi dán JWT.
"""
import copy
import json
import re

from app.rules import Access, match_rule

HIDDEN_PREFIXES = ("/internal",)
HIDDEN_PATHS = {"/health", "/ready"}
_REF = re.compile(r"^#/components/schemas/(.+)$")
_PARAM = re.compile(r"\{[^}]+\}")


def _rename_refs(node, mapping: dict[str, str]) -> None:
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            m = _REF.match(ref)
            if m and m.group(1) in mapping:
                node["$ref"] = f"#/components/schemas/{mapping[m.group(1)]}"
        for v in node.values():
            _rename_refs(v, mapping)
    elif isinstance(node, list):
        for v in node:
            _rename_refs(v, mapping)


def merge_openapi(docs: dict[str, dict], title: str = "Online Food Ordering API") -> dict:
    """docs: {tên service: openapi dict}. Trả về một openapi dict đã gộp."""
    merged = {
        "openapi": "3.1.0",
        "info": {
            "title": title,
            "version": "1.0.0",
            "description": "Tài liệu gộp của Auth, Restaurant, Order, Payment, Delivery qua Gateway.",
        },
        "paths": {},
        "components": {
            "schemas": {},
            "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}},
        },
        "tags": [],
    }
    seen_tags: set[str] = set()

    for service in sorted(docs):
        doc = copy.deepcopy(docs[service])
        schemas = doc.get("components", {}).get("schemas", {})

        mapping: dict[str, str] = {}
        for name, schema in schemas.items():
            existing = merged["components"]["schemas"].get(name)
            if existing is not None and json.dumps(existing, sort_keys=True) != json.dumps(schema, sort_keys=True):
                mapping[name] = f"{service.capitalize()}{name}"
        _rename_refs(doc, mapping)
        for name, schema in doc.get("components", {}).get("schemas", {}).items():
            merged["components"]["schemas"][mapping.get(name, name)] = schema

        for path, item in doc.get("paths", {}).items():
            if path.startswith(HIDDEN_PREFIXES) or path in HIDDEN_PATHS:
                continue
            kept = {}
            for method, op in item.items():
                rule = match_rule(method, _PARAM.sub("1", path))  # {id} -> số để khớp mẫu
                if rule is None or not isinstance(op, dict):
                    continue
                if rule.access is not Access.PUBLIC:
                    op["security"] = [{"bearerAuth": []}]
                kept[method] = op
                for tag in op.get("tags", []):
                    if tag not in seen_tags:
                        seen_tags.add(tag)
                        merged["tags"].append({"name": tag})
            if kept:
                merged["paths"].setdefault(path, {}).update(kept)
    return merged
