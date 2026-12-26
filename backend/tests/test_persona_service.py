import json
from copy import deepcopy
from unittest.mock import Mock

import pytest

from app.services.persona_service import PersonaService
from app.utils.llm_client import LLMResponseError


def response(count=12):
    return {"personas": [{
        "name": f"Customer {i}", "age": 25 + i,
        "income_level": "Middle income",
        "shopping_habits": ["Compares prices online"],
        "tech_savviness": "Comfortable with mobile apps",
        "pain_points": ["Limited time to compare products"],
    } for i in range(count)]}


@pytest.mark.parametrize("count", [10, 12, 15])
def test_generates_requested_group_from_brief(count):
    client = Mock()
    client.chat_json.return_value = response(count)
    result = PersonaService(client).generate_personas("Sản phẩm", "Khách hàng", count)
    assert len(result["personas"]) == count
    json.dumps(result, ensure_ascii=False)
    brief = json.loads(client.chat_json.call_args.kwargs["messages"][1]["content"])
    assert brief == {"product_description": "Sản phẩm", "target_customers": "Khách hàng", "count": count}


@pytest.mark.parametrize("product,target,count", [
    ("", "Customers", 12), ("Product", "  ", 12),
    (None, "Customers", 12), ("Product", "Customers", 9),
    ("Product", "Customers", 16), ("Product", "Customers", True),
])
def test_invalid_input_never_calls_llm(product, target, count):
    client = Mock()
    with pytest.raises(ValueError):
        PersonaService(client).generate_personas(product, target, count)
    client.chat_json.assert_not_called()


@pytest.mark.parametrize("field,value", [
    ("age", True), ("age", "25"), ("age", 0),
    ("income_level", ""), ("shopping_habits", "online"),
    ("pain_points", []), ("tech_savviness", None),
    ("name", "Customer 1"),
])
def test_retries_invalid_schema_once(field, value):
    invalid = response()
    invalid["personas"][0][field] = value
    client = Mock()
    client.chat_json.side_effect = [invalid, response()]
    assert len(PersonaService(client).generate_personas("Product", "Customers")["personas"]) == 12
    assert client.chat_json.call_count == 2


@pytest.mark.parametrize("invalid", [response(9), {}, {"personas": [{}] * 12}])
def test_persistent_invalid_output_fails(invalid):
    client = Mock()
    client.chat_json.side_effect = [deepcopy(invalid), deepcopy(invalid)]
    with pytest.raises(LLMResponseError):
        PersonaService(client).generate_personas("Product", "Customers")
    assert client.chat_json.call_count == 2


def test_malformed_json_is_retried_but_provider_errors_propagate():
    client = Mock()
    client.chat_json.side_effect = [LLMResponseError("Invalid JSON"), response()]
    PersonaService(client).generate_personas("Product", "Customers")
    client.chat_json.side_effect = RuntimeError("Provider unavailable")
    client.chat_json.reset_mock()
    with pytest.raises(RuntimeError, match="Provider unavailable"):
        PersonaService(client).generate_personas("Product", "Customers")
    assert client.chat_json.call_count == 1


def test_default_client_uses_shared_configuration(monkeypatch):
    factory = Mock()
    monkeypatch.setattr("app.services.persona_service.LLMClient", factory)
    assert PersonaService().llm_client is factory.return_value
    factory.assert_called_once_with()
