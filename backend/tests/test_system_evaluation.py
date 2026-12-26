"""Offline comparison and persistence checks for the system evaluation page."""

from types import SimpleNamespace

import pytest

from app import create_app
from app.api import evaluation as evaluation_api
from app.services import system_evaluation as evaluation
from app.services.report_agent import ReportStatus


def report():
    return SimpleNamespace(
        report_id="report_test1", simulation_id="sim_test1",
        status=ReportStatus.COMPLETED, completed_at="2026-10-25T12:00:00",
        json_report={
            "nps": {"score": 20, "scored_participants": 10, "total_participants": 12},
            "price_sensitivity": {"acceptable_prices": [
                {"agent_id": 1, "amount": 100, "currency": "VND", "unit": "sản phẩm", "platform": "reddit"},
                {"agent_id": 2, "amount": 200, "currency": "VND", "unit": "sản phẩm", "platform": "reddit"},
                {"agent_id": 1, "amount": 500, "currency": "VND", "unit": "sản phẩm", "platform": "twitter"},
            ]},
            "top_liked_features": [{"feature": "Nhỏ gọn"}, {"feature": "Nhanh"}],
            "top_purchase_barriers": [{"barrier": "Giá cao"}],
        },
    )


def survey(group):
    return {"sample_size": 100, "nps": 0, "median_acceptable_price": 175,
            "price_group": group, "top_features": ["nhỏ gọn", "Bền"],
            "top_barriers": ["Giá cao"], "source": "Khảo sát khách thật", "survey_date": "2026-10-25"}


def test_prediction_comparison_and_missing_values():
    predicted = evaluation.prediction(report())
    reddit = next(group for group in predicted["price_groups"] if group["platform"] == "reddit")
    assert reddit["median"] == 150
    assert predicted["purchase_intent_rate"] is None
    result = evaluation.compare(predicted, survey(reddit["key"]))
    assert result["nps_absolute_error"] == 20
    assert result["price_absolute_error"] == 25
    assert result["features"]["precision_at_3"] == .5
    assert result["barriers"]["recall_at_3"] == 1
    assert evaluation.compare(predicted, None) is None
    with pytest.raises(ValueError):
        evaluation.validate_observation({"sample_size": 10, "nps": "0"})


def test_evaluation_api_persists_real_benchmark_and_rejects_wrong_group(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "EVALUATION_DIR", str(tmp_path / "evaluations"))
    monkeypatch.setattr(evaluation.ReportManager, "list_reports", lambda limit: [report()])
    monkeypatch.setattr(evaluation_api.ReportManager, "get_report", lambda report_id: report() if report_id == "report_test1" else None)
    monkeypatch.setattr(evaluation, "_product_name", lambda *_: "Mini Brew")
    app = create_app()
    client = app.test_client()
    initial = client.get('/api/evaluation').json['data']
    assert initial['summary']['benchmarked'] == 0
    assert initial['summary']['nps_mae'] is None
    predicted = initial['reports'][0]['prediction']
    reddit = next(group for group in predicted['price_groups'] if group['platform'] == 'reddit')
    invalid = client.put('/api/evaluation/report_test1/benchmark', json=survey('wrong group'))
    assert invalid.status_code == 400
    saved = client.put('/api/evaluation/report_test1/benchmark', json=survey(reddit['key']))
    assert saved.status_code == 200
    assert saved.json['data']['comparison']['nps_absolute_error'] == 20
    dashboard = client.get('/api/evaluation').json['data']
    assert dashboard['summary']['benchmarked'] == 1
    assert dashboard['summary']['price_mae_vnd'] == 25
    assert dashboard['reports'][0]['observation']['sample_size'] == 100
    assert client.put('/api/evaluation/report_test1/benchmark', json={"sample_size": 10, "nps": 101}).status_code == 400
