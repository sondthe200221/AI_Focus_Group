"""Compare saved synthetic Focus Group reports with human survey benchmarks."""

import json
import math
import os
import re
import statistics
import tempfile
from datetime import datetime, timezone

from ..config import Config
from .report_agent import ReportManager, ReportStatus
from .simulation_manager import SimulationManager


EVALUATION_DIR = os.path.join(Config.UPLOAD_FOLDER, "evaluations")
REPORT_ID_PATTERN = re.compile(r"^report_[a-zA-Z0-9_-]+$")


def _number(value, minimum, maximum=None):
    if type(value) not in (int, float) or not math.isfinite(value):
        return False
    return value >= minimum and (maximum is None or value <= maximum)


def _labels(value, field):
    if not isinstance(value, list) or len(value) > 3 or any(
        not isinstance(item, str) or not item.strip() or len(item) > 160 for item in value
    ):
        raise ValueError(f"{field} must contain up to three non-empty labels")
    return [item.strip() for item in value]


def validate_observation(data):
    """Keep missing survey outcomes distinct from numerical zero."""
    if not isinstance(data, dict):
        raise ValueError("Survey benchmark must be a JSON object")
    sample_size = data.get("sample_size")
    if type(sample_size) is not int or not 1 <= sample_size <= 1_000_000:
        raise ValueError("sample_size must be a positive integer")
    nps = data.get("nps")
    if nps is not None and not _number(nps, -100, 100):
        raise ValueError("nps must be between -100 and 100")
    price = data.get("median_acceptable_price")
    if price is not None and not _number(price, 0):
        raise ValueError("median_acceptable_price must be non-negative")
    group = data.get("price_group")
    if price is not None and not isinstance(group, str):
        raise ValueError("price_group is required for a price benchmark")
    source = data.get("source", "")
    if not isinstance(source, str) or len(source) > 300:
        raise ValueError("source must be at most 300 characters")
    date = data.get("survey_date", "")
    if not isinstance(date, str) or (date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)):
        raise ValueError("survey_date must be YYYY-MM-DD")
    if date:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("survey_date is not a valid date") from exc
    normalized = {
        "sample_size": sample_size,
        "nps": nps,
        "median_acceptable_price": price,
        "price_group": group if price is not None else None,
        "top_features": _labels(data.get("top_features", []), "top_features"),
        "top_barriers": _labels(data.get("top_barriers", []), "top_barriers"),
        "source": source.strip(),
        "survey_date": date,
    }
    if not any((nps is not None, price is not None, normalized["top_features"], normalized["top_barriers"])):
        raise ValueError("Enter at least one real survey outcome")
    return normalized


def _observation_path(report_id):
    if not REPORT_ID_PATTERN.fullmatch(report_id):
        raise ValueError("Invalid report ID")
    return os.path.join(EVALUATION_DIR, f"{report_id}.json")


def get_observation(report_id):
    path = _observation_path(report_id)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_observation(report_id, data):
    normalized = validate_observation(data)
    path = _observation_path(report_id)
    os.makedirs(EVALUATION_DIR, exist_ok=True)
    normalized["updated_at"] = datetime.now(timezone.utc).isoformat()
    descriptor, temporary = tempfile.mkstemp(prefix=".evaluation-", suffix=".json", dir=EVALUATION_DIR)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(normalized, handle, ensure_ascii=False, indent=2)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return normalized


def delete_observation(report_id):
    path = _observation_path(report_id)
    if os.path.exists(path):
        os.unlink(path)


def _price_groups(prices):
    groups = {}
    for item in prices if isinstance(prices, list) else []:
        if not isinstance(item, dict) or not _number(item.get("amount"), 0):
            continue
        currency, unit = item.get("currency"), item.get("unit")
        platform = item.get("platform") or (item.get("evidence") or {}).get("platform")
        agent_id = item.get("agent_id")
        if not all((currency, unit, platform)) or agent_id is None:
            continue
        key = json.dumps([currency, unit, platform], ensure_ascii=False)
        groups.setdefault(key, {"key": key, "currency": currency, "unit": unit,
                                "platform": platform, "by_persona": {}})["by_persona"][str(agent_id)] = item["amount"]
    return [{"key": group["key"], "currency": group["currency"], "unit": group["unit"],
             "platform": group["platform"], "responses": len(group["by_persona"]),
             "median": statistics.median(group["by_persona"].values())}
            for group in groups.values()]


def _ranked_labels(items, field):
    return [item[field] for item in (items or [])[:3]
            if isinstance(item, dict) and isinstance(item.get(field), str) and item[field].strip()]


def prediction(report):
    data = report.json_report or {}
    nps = data.get("nps") or {}
    price = data.get("price_sensitivity") or {}
    score = nps.get("score")
    return {
        "nps": score if _number(score, -100, 100) and nps.get("scored_participants", 0) > 0 else None,
        "nps_coverage": {"scored": nps.get("scored_participants", 0),
                         "total": nps.get("total_participants", 0)},
        "price_groups": _price_groups(price.get("acceptable_prices")),
        "top_features": _ranked_labels(data.get("top_liked_features"), "feature"),
        "top_barriers": _ranked_labels(data.get("top_purchase_barriers"), "barrier"),
        "purchase_intent_rate": None,  # No structured rate in the current report schema.
    }


def _overlap(predicted, actual):
    if not predicted or not actual:
        return None
    normalized = lambda values: {" ".join(value.casefold().split()) for value in values[:3]}
    a, b = normalized(predicted), normalized(actual)
    matches = len(a & b)
    return {"matches": matches, "precision_at_3": round(matches / len(a), 4),
            "recall_at_3": round(matches / len(b), 4)}


def compare(predicted, observed):
    if not observed:
        return None
    selected = next((group for group in predicted["price_groups"]
                     if group["key"] == observed.get("price_group")), None)
    actual_price = observed.get("median_acceptable_price")
    actual_nps = observed.get("nps")
    return {
        "nps_absolute_error": round(abs(predicted["nps"] - actual_nps), 2)
        if predicted["nps"] is not None and actual_nps is not None else None,
        "price_absolute_error": round(abs(selected["median"] - actual_price), 2)
        if selected is not None and actual_price is not None else None,
        "price_group": selected,
        "features": _overlap(predicted["top_features"], observed.get("top_features")),
        "barriers": _overlap(predicted["top_barriers"], observed.get("top_barriers")),
    }


def _product_name(simulation_id, fallback):
    if not re.fullmatch(r"sim_[a-zA-Z0-9_-]+", simulation_id):
        return fallback
    path = os.path.join(SimulationManager.SIMULATION_DATA_DIR, simulation_id, "simulation_config.json")
    try:
        with open(path, encoding="utf-8") as handle:
            name = json.load(handle).get("product_name")
            if isinstance(name, str) and name.strip():
                return name.strip()
    except (OSError, ValueError):
        pass
    return fallback


def _mean(values):
    return round(sum(values) / len(values), 2) if values else None


def evaluation_dashboard():
    rows = []
    for report in ReportManager.list_reports(limit=1000):
        if (report.status != ReportStatus.COMPLETED or not isinstance(report.json_report, dict)
                or not REPORT_ID_PATTERN.fullmatch(report.report_id)):
            continue
        predicted = prediction(report)
        observed = get_observation(report.report_id)
        rows.append({"report_id": report.report_id, "simulation_id": report.simulation_id,
                     "product_name": _product_name(report.simulation_id, report.report_id),
                     "completed_at": report.completed_at, "prediction": predicted,
                     "observation": observed, "comparison": compare(predicted, observed)})
    comparisons = [row["comparison"] for row in rows if row["comparison"]]
    nps_errors = [item["nps_absolute_error"] for item in comparisons if item["nps_absolute_error"] is not None]
    price_errors = [item["price_absolute_error"] for item in comparisons if item["price_absolute_error"] is not None
                    and item["price_group"]["currency"] == "VND"
                    and item["price_group"]["unit"].casefold().strip() == "sản phẩm"]
    return {"summary": {"reports": len(rows), "benchmarked": len(comparisons),
                        "nps_mae": _mean(nps_errors), "nps_cases": len(nps_errors),
                        "price_mae_vnd": _mean(price_errors), "price_cases_vnd": len(price_errors),
                        "features_precision_at_3": _mean([item["features"]["precision_at_3"] for item in comparisons if item["features"]]),
                        "barriers_precision_at_3": _mean([item["barriers"]["precision_at_3"] for item in comparisons if item["barriers"]])},
            "reports": rows}
