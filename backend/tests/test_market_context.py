import json
import io

import pytest

from app.services.market_context import (
    MarketContextError, build_market_documents, market_provenance, validate_grounding,
)
from app.services.persona_service import PersonaService
from app import create_app
from app.api import graph as graph_api
from app.models.project import ProjectManager


QUOTE = "Người mua quan tâm đến độ bền và giá cả khi chọn sản phẩm."
MANIFEST = [{"filename": "market-report-1.txt", "title": "Nghiên cứu nhu cầu",
             "publisher": "Nhóm khảo sát A", "market": "Khách hàng Việt Nam", "published_date": "2026-01-01"}]


def test_market_document_manifest_quotes_and_budget():
    documents = build_market_documents(MANIFEST, [{"filename": "market-report-1.txt", "text": QUOTE}])
    assert documents[0]["sha256"]
    assert documents[0]["source_id"] == "market_1"
    grounding = [{"name": "Khách hàng A", "evidence": [{"source_id": "market_1", "quote": QUOTE}],
                  "assumptions": ["Danh tính giả lập"]}]
    validate_grounding(grounding, [{"name": "Khách hàng A"}], documents)
    assert market_provenance(documents, grounding)["grounded_personas"] == 1
    assert "text" not in market_provenance(documents, grounding)["sources"][0]
    with pytest.raises(ValueError, match="not found"):
        validate_grounding([{**grounding[0], "evidence": [{"source_id": "market_1", "quote": "Một số liệu được AI tự bịa ra trong báo cáo"}]}],
                           [{"name": "Khách hàng A"}], documents)
    with pytest.raises(MarketContextError, match="30.000"):
        build_market_documents(MANIFEST, [{"filename": "market-report-1.txt", "text": "a" * 30001}])
    with pytest.raises(MarketContextError, match="Không đọc được"):
        build_market_documents(MANIFEST, [])


def test_market_grounding_is_required_and_retryable():
    documents = build_market_documents(MANIFEST, [{"filename": "market-report-1.txt", "text": QUOTE}])
    personas = [{"name": f"Khách {index}", "age": 20 + index,
                 "income_level": "trung bình", "shopping_habits": ["mua trực tuyến"],
                 "tech_savviness": "tốt", "pain_points": ["giá cao"]} for index in range(12)]
    grounding = [{"name": persona["name"], "evidence": [{"source_id": "market_1", "quote": QUOTE}],
                  "assumptions": ["Danh tính giả lập"]} for persona in personas]

    class Client:
        def __init__(self):
            self.calls = []

        def chat_json(self, **kwargs):
            self.calls.append(kwargs)
            return {"personas": personas, "grounding": grounding if len(self.calls) > 1 else []}

    client = Client()
    result = PersonaService(client).generate_personas("Sản phẩm", "Khách mục tiêu", market_documents=documents)
    assert len(client.calls) == 2
    assert len(result["grounding"]) == 12
    assert json.loads(client.calls[0]["messages"][1]["content"])["market_documents"] == documents


def test_market_upload_persists_extracted_source_before_persona_generation(tmp_path, monkeypatch):
    class Ontology:
        def generate(self, **_kwargs):
            return {"entity_types": [], "edge_types": [], "analysis_summary": "ready"}

    monkeypatch.setattr(ProjectManager, "PROJECTS_DIR", str(tmp_path))
    monkeypatch.setattr(graph_api, "OntologyGenerator", Ontology)
    app = create_app()
    app.config.update(TESTING=True)
    brief = {"product_name": "Máy pha cà phê", "product_description": "Pha cà phê tại nhà",
             "target_customers": "Người đi làm", "proposed_price": {"amount": 1500000},
             "market_reports": MANIFEST}
    response = app.test_client().post('/api/graph/ontology/generate', data={
        "simulation_requirement": "Khảo sát sản phẩm",
        "files": [(io.BytesIO(json.dumps(brief, ensure_ascii=False).encode()), "product-brief.txt"),
                  (io.BytesIO(QUOTE.encode()), "market-report-1.txt")],
    }, content_type='multipart/form-data')
    assert response.status_code == 200
    project_id = response.json["data"]["project_id"]
    stored = ProjectManager.get_market_documents(project_id)
    assert stored[0]["text"] == QUOTE
    assert stored[0]["publisher"] == "Nhóm khảo sát A"
