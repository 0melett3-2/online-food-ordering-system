"""OpenAPI gộp ở Gateway."""
import httpx

from app.openapi_merge import merge_openapi
from tests.conftest import state


def _doc(paths, schemas=None):
    return {"openapi": "3.1.0", "info": {"title": "x", "version": "1"}, "paths": paths,
            "components": {"schemas": schemas or {}}}


def _op(tag="t", ref=None):
    body = {"content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{ref}"}}}} if ref else {}
    return {"tags": [tag], "responses": {"200": {"description": "ok", **body}}}


def test_merge_hides_internal_and_unrouted_paths():
    merged = merge_openapi({
        "order": _doc({
            "/orders": {"get": _op("orders"), "post": _op("orders")},
            "/internal/ping": {"get": _op("internal")},
            "/health": {"get": _op("system")},
            "/orders/{order_id}": {"get": _op("orders")},
            "/_test/x": {"get": _op("x")},                       # không có trong danh sách trắng
        }),
    })
    assert set(merged["paths"]) == {"/orders", "/orders/{order_id}"}
    assert [t["name"] for t in merged["tags"]] == ["orders"]


def test_merge_adds_bearer_only_for_protected_routes():
    merged = merge_openapi({
        "restaurant": _doc({"/restaurants": {"get": _op(), "post": _op()}}),
    })
    assert "security" not in merged["paths"]["/restaurants"]["get"]       # công khai
    assert merged["paths"]["/restaurants"]["post"]["security"] == [{"bearerAuth": []}]  # admin
    assert merged["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer"


def test_merge_renames_conflicting_schemas_and_rewrites_refs():
    page_a = {"type": "object", "properties": {"items": {"type": "array"}}}
    page_b = {"type": "object", "properties": {"total": {"type": "integer"}}}
    merged = merge_openapi({
        "order": _doc({"/orders": {"get": _op(ref="Page")}}, {"Page": page_a, "Same": {"type": "string"}}),
        "restaurant": _doc({"/restaurants": {"get": _op(ref="Page")}}, {"Page": page_b, "Same": {"type": "string"}}),
    })
    schemas = merged["components"]["schemas"]
    assert set(schemas) == {"Page", "RestaurantPage", "Same"}  # trùng nội dung thì giữ một bản
    ref = lambda p: merged["paths"][p]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    assert ref("/orders") == "#/components/schemas/Page"
    assert ref("/restaurants") == "#/components/schemas/RestaurantPage"
    assert schemas["RestaurantPage"] == page_b


def test_docs_page_and_merged_endpoint(client):
    def handler(request):
        if request.url.path == "/openapi.json":
            return httpx.Response(200, json=_doc({"/orders": {"get": _op("orders")}}))
        return httpx.Response(404)
    state["handler"] = handler
    assert "swagger" in client.get("/docs").text.lower()
    r = client.get("/openapi.json")
    assert r.status_code == 200 and "/orders" in r.json()["paths"]


def test_partial_result_is_not_cached(client):
    client.app.state.merged_openapi = None
    def handler(request):
        if request.url.host == "order-service" and request.url.path == "/openapi.json":
            return httpx.Response(200, json=_doc({"/orders": {"get": _op()}}))
        raise httpx.ConnectError("down")
    state["handler"] = handler
    assert "/orders" in client.get("/openapi.json").json()["paths"]
    assert client.app.state.merged_openapi is None   # thiếu service nên chưa lưu đệm
