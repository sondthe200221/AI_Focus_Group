"""Human benchmark entry and project-level evaluation dashboard."""

import re

from flask import jsonify, request

from . import evaluation_bp
from ..services.report_agent import ReportManager, ReportStatus
from ..services.system_evaluation import (
    compare, delete_observation, evaluation_dashboard, prediction,
    save_observation, validate_observation,
)


@evaluation_bp.route('', methods=['GET'])
def get_dashboard():
    return jsonify({"success": True, "data": evaluation_dashboard()})


@evaluation_bp.route('/<report_id>/benchmark', methods=['PUT', 'DELETE'])
def benchmark(report_id):
    if not re.fullmatch(r"report_[a-zA-Z0-9_-]+", report_id):
        return jsonify({"success": False, "error": "Invalid report ID"}), 400
    report = ReportManager.get_report(report_id)
    if not report or report.status != ReportStatus.COMPLETED or not isinstance(report.json_report, dict):
        return jsonify({"success": False, "error": "Completed structured report not found"}), 404
    if request.method == 'DELETE':
        delete_observation(report_id)
        return jsonify({"success": True, "data": {"deleted": True}})
    try:
        submitted = validate_observation(request.get_json(silent=True))
        predicted = prediction(report)
        if submitted["median_acceptable_price"] is not None and not any(
            group["key"] == submitted["price_group"] for group in predicted["price_groups"]
        ):
            raise ValueError("Select a price group present in this report")
        observation = save_observation(report_id, submitted)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    return jsonify({"success": True, "data": {"observation": observation,
                                              "comparison": compare(predicted, observation)}})
