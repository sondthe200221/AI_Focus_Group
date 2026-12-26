import csv
import json

import pytest

from app.services import simulation_manager as module
from app.services.focus_group_setup import (
    focus_group_rounds, parse_product_brief,
)
from app.services.oasis_profile_generator import OasisProfileGenerator
from app.services.simulation_manager import SimulationManager
from app.services.zep_entity_reader import EntityNode, FilteredEntities


BRIEF = {
    "product_name": "Mini Brew",
    "product_description": "Máy pha cà phê cầm tay",
    "target_customers": "Nhân viên văn phòng",
    "proposed_price": {"amount": 1500000, "currency": "VND", "unit": "sản phẩm"},
}


def fake_personas(count=12):
    return [{
        "name": f"Khách hàng {i}", "age": 24 + i,
        "income_level": "trung bình", "shopping_habits": ["mua trực tuyến"],
        "tech_savviness": "thành thạo", "pain_points": ["giá cao"],
    } for i in range(count)]


def test_brief_parsing_and_discussion_budget():
    wrapped = "\n=== product-brief.txt ===\n" + json.dumps(BRIEF, ensure_ascii=False)
    assert parse_product_brief(wrapped) == BRIEF
    assert parse_product_brief("", "Thông tin sản phẩm:\n" + json.dumps(BRIEF, ensure_ascii=False)) == BRIEF
    assert parse_product_brief("A general news article") is None
    for count in range(10, 16):
        rounds = focus_group_rounds(count)
        assert rounds % 3 == 0
        assert rounds * count >= 144
    assert focus_group_rounds(12) == 12
    with pytest.raises(ValueError):
        focus_group_rounds(2)


@pytest.mark.parametrize("graph_nodes", [0, 2])
@pytest.mark.parametrize("with_market", [False, True])
def test_product_brief_prepares_twelve_profiles_and_matching_agent_config(tmp_path, monkeypatch, graph_nodes, with_market):
    class Reader:
        def filter_defined_entities(self, **_kwargs):
            segments = [EntityNode(
                uuid=f"segment-{i}", name=f"Segment {i}", labels=["CustomerSegment"],
                summary="Khách hàng mục tiêu", attributes={},
            ) for i in range(graph_nodes)]
            return FilteredEntities(segments, {"CustomerSegment"} if segments else set(),
                                    graph_nodes, graph_nodes)

    class PersonaLLM:
        calls = []

        def generate_personas(self, product_description, target_customers, count, market_documents=None):
            self.calls.append((product_description, target_customers, count, bool(market_documents)))
            result = {"personas": fake_personas(count)}
            if market_documents:
                result["grounding"] = [{"name": persona["name"], "evidence": [],
                                        "assumptions": ["Danh tính giả lập"]} for persona in result["personas"]]
            return result

    class UnusedSocialConfig:
        def __init__(self):
            raise AssertionError("Focus Group must not generate a social activity schedule")

    monkeypatch.setattr(SimulationManager, "SIMULATION_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(module, "ZepEntityReader", Reader)
    monkeypatch.setattr(module, "PersonaService", PersonaLLM)
    monkeypatch.setattr(module, "OasisProfileGenerator", lambda **_kwargs: object.__new__(OasisProfileGenerator))
    monkeypatch.setattr(module, "SimulationConfigGenerator", UnusedSocialConfig)
    docs = [{"source_id": "market_1", "filename": "market-report-1.txt", "title": "Khảo sát",
             "publisher": "Nhóm A", "market": "Việt Nam", "published_date": "2026-01-01",
             "text": "Nhu cầu thực tế trong thị trường", "sha256": "abc"}]
    monkeypatch.setattr(module.ProjectManager, "get_market_documents", lambda _project_id: docs)

    manager = SimulationManager()
    state = manager.create_simulation("project", "graph")
    brief = {**BRIEF}
    if with_market:
        brief["market_reports"] = [{"filename": "market-report-1.txt", "title": "Khảo sát",
                                    "publisher": "Nhóm A", "market": "Việt Nam", "published_date": "2026-01-01"}]
    state = manager.prepare_simulation(
        state.simulation_id, "Research Mini Brew",
        "=== product-brief.txt ===\n" + json.dumps(brief, ensure_ascii=False),
    )
    folder = tmp_path / state.simulation_id
    config = json.loads((folder / "simulation_config.json").read_text(encoding="utf-8"))
    reddit = json.loads((folder / "reddit_profiles.json").read_text(encoding="utf-8"))
    with (folder / "twitter_profiles.csv").open(encoding="utf-8", newline="") as handle:
        twitter = list(csv.DictReader(handle))

    assert PersonaLLM.calls == [(BRIEF["product_description"], BRIEF["target_customers"], 12, with_market)]
    assert (state.entities_count, state.profiles_count) == (12, 12)
    assert len(config["agent_configs"]) == len(reddit) == len(twitter) == 12
    assert [row["agent_id"] for row in config["agent_configs"]] == list(range(12))
    assert [row["name"] for row in reddit] == [row["name"] for row in twitter]
    assert "Thói quen mua sắm" in twitter[0]["user_char"]
    assert config["graph_id"] == "graph"
    assert config["time_config"]["total_simulation_hours"] == 12
    assert config["time_config"]["minutes_per_round"] == 60
    assert config["event_config"]["initial_posts"] == []
    assert config["proposed_price"] == BRIEF["proposed_price"]
    assert config["focus_group"] == {
        "persona_count": 12, "stages": 3, "planned_statements_per_room": 144,
    }
    assert config["market_context"]["mode"] == ("market_documents" if with_market else "brief_only")
    if with_market:
        assert config["market_context"]["sources"][0]["title"] == "Khảo sát"
        assert "text" not in config["market_context"]["sources"][0]
