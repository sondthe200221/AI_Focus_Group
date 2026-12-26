"""Offline contract tests; no Gemini, Zep, or OASIS installation required."""

from copy import deepcopy
import importlib.util
import json
import logging
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


def load_report_module():
    # Isolate only the optional service imports; execute the real report module.
    prefix = "_focus_group_report_tests"
    modules = {}
    for suffix in ("", ".services", ".utils"):
        module = types.ModuleType(prefix + suffix)
        module.__path__ = []
        modules[module.__name__] = module
    config = types.SimpleNamespace(UPLOAD_FOLDER="unused", LLM_MODEL_NAME="gemini-test",
                                   LLM_BASE_URL="https://gemini.example/v1beta/openai")
    error_class = type("LLMResponseError", (ValueError,), {})
    modules[prefix + ".config"] = types.SimpleNamespace(Config=config)
    modules[prefix + ".utils.llm_client"] = types.SimpleNamespace(LLMClient=Mock(), LLMResponseError=error_class)
    modules[prefix + ".utils.logger"] = types.SimpleNamespace(get_logger=logging.getLogger)
    modules[prefix + ".utils.locale"] = types.SimpleNamespace(
        get_language_instruction=lambda: "", t=lambda key, **kw: key)
    modules[prefix + ".services.zep_tools"] = types.SimpleNamespace(
        ZepToolsService=Mock(side_effect=AssertionError("JSON reporting must not query Zep")),
        SearchResult=object, InsightForgeResult=object, PanoramaResult=object, InterviewResult=object)
    runner = types.SimpleNamespace(RUN_STATE_DIR="unused")
    modules[prefix + ".services.simulation_runner"] = types.SimpleNamespace(SimulationRunner=runner)
    name = prefix + ".services.report_agent"
    path = Path(__file__).resolve().parents[1] / "app/services/report_agent.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    modules[name] = module
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module, modules, config, runner


REPORT, MODULES, CONFIG, RUNNER = load_report_module()


def record(key, agent, content, platform="reddit", seed=False):
    return {"record_id": key, "agent_id": str(agent), "platform": platform,
            "action": "CREATE_POST", "authored_text": content, "payload": {"content": content},
            "timestamp": "2026-10-24", "is_seed": seed}


def quote(key, content):
    return {"record_id": key, "quote": content}


def empty_analysis():
    return {"recommendation_ratings": [], "price_sensitivity": {"summary": "No data", "findings": []},
            "liked_features": [], "purchase_barriers": []}


class FocusGroupReportTests(unittest.TestCase):
    def setUp(self):
        test_dir = Path(__file__).resolve().parent
        self.temp = tempfile.TemporaryDirectory(prefix="focus-report-", dir=test_dir)
        assert Path(self.temp.name).resolve().parent == test_dir
        self.addCleanup(self.temp.cleanup)
        self.modules = patch.dict(sys.modules, MODULES)
        self.modules.start()
        self.addCleanup(self.modules.stop)
        CONFIG.UPLOAD_FOLDER = self.temp.name
        RUNNER.RUN_STATE_DIR = str(Path(self.temp.name) / "simulations")
        REPORT.ReportManager.REPORTS_DIR = str(Path(self.temp.name) / "reports")
        self.folder = Path(RUNNER.RUN_STATE_DIR) / "sim-test"
        self.folder.mkdir(parents=True)
        self.client = Mock()
        self.agent = REPORT.ReportAgent("graph", "sim-test", "Product concept", llm_client=self.client)

    def write_db(self, platform, rows):
        with closing(sqlite3.connect(self.folder / f"{platform}_simulation.db")) as conn:
            conn.execute("CREATE TABLE trace (user_id INTEGER, action TEXT, info TEXT, created_at TEXT)")
            conn.executemany("INSERT INTO trace VALUES (?, ?, ?, ?)", rows)
            conn.commit()

    def write_log(self, platform, rows):
        path = self.folder / platform / "actions.jsonl" if platform else self.folder / "actions.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8")

    def test_reads_all_trace_rows_and_other_platform_fallback_without_duplicates(self):
        content = "Tính năng hữu ích " * 1000
        rows = [(i % 12, "create_post", json.dumps({"content": content}), str(i)) for i in range(1001)]
        rows.append((1, "interview", json.dumps({"response": "I recommend it 9/10"}), "1002"))
        self.write_db("reddit", rows)
        self.write_log("reddit", [{"agent_id": 0, "action_args": {"content": "Duplicate copy"}}])
        self.write_log("twitter", [{"agent_id": 1, "action_type": "CREATE_COMMENT", "action_args": {"content": "Too pricey"}}])
        self.write_log("", [{"platform": "reddit", "agent_id": 1, "action_args": {"content": "Legacy duplicate"}}])
        records, sources, config = self.agent._load_discussion_logs()
        self.assertEqual(len(records), 1003)
        self.assertEqual(records[1]["authored_text"], content)
        self.assertIn("I recommend it 9/10", records[-1]["authored_text"])
        self.assertIn("reddit_simulation.db", sources)
        self.assertNotIn("Duplicate copy", json.dumps(records))

    def test_nps_calculated_in_code_and_top_three_ranked_by_unique_participants(self):
        records = [record("a", 1, "I recommend it 9/10. Timer is great."),
                   record("b", 2, "I recommend it 8/10. Timer is great."),
                   record("c", 3, "I recommend it 6/10. Too pricey."),
                   record("d", 4, "Nice color, size, timer, warranty.")]
        analysis = empty_analysis()
        analysis["recommendation_ratings"] = [
            {"score": score, "evidence": quote(row["record_id"], row["authored_text"])}
            for score, row in zip((9, 8, 6), records)]
        analysis["liked_features"] = [
            {"feature": "Timer", "evidence": [quote("a", "Timer is great."), quote("a", "Timer is great."), quote("b", "Timer is great.")]},
            *[{"feature": label, "evidence": [quote("d", "Nice color, size, timer, warranty.")]}
              for label in ("Color", "Size", "Warranty")],
        ]
        analysis["price_sensitivity"] = {"summary": "Price concerns", "findings": [
            {"finding": "Price is a barrier", "evidence": [quote("c", "Too pricey.")]}]}
        analysis["purchase_barriers"] = [{"barrier": "Price", "evidence": [quote("c", "Too pricey.")]}]
        result = self.agent._finalize_focus_group(analysis, records, [], {"agent_configs": [{"agent_id": 5}]})
        self.assertEqual(result["nps"]["score"], 0)
        self.assertEqual(result["nps"]["promoters_pct"], 33.33)
        self.assertEqual(result["nps"]["unscored_participants"], 2)
        self.assertEqual(len(result["top_liked_features"]), 3)
        self.assertEqual(result["top_liked_features"][0]["participant_count"], 2)
        self.assertEqual(len(result["top_purchase_barriers"]), 1)

    def test_latest_rating_and_conflicting_parallel_rooms(self):
        records = [record("a", 1, "Recommend 4/10"), record("b", 1, "Now recommend 10/10"),
                   record("c", 1, "Recommend 8/10", platform="twitter")]
        analysis = empty_analysis()
        analysis["recommendation_ratings"] = [
            {"score": score, "evidence": quote(row["record_id"], row["authored_text"])}
            for score, row in zip((4, 10, 8), records)]
        result = self.agent._finalize_focus_group(analysis, records, [], {})
        self.assertIsNone(result["nps"]["score"])
        self.assertEqual(result["nps"]["conflicting_participants"], ["1"])
        analysis["recommendation_ratings"].pop()
        result = self.agent._finalize_focus_group(analysis, records[:2], [], {})
        self.assertEqual(result["nps"]["score"], 100)
        self.assertEqual(result["nps"]["scored_participants"], 1)

    def test_no_inferred_nps_or_padded_findings(self):
        result = self.agent._finalize_focus_group(empty_analysis(), [record("a", 1, "I might buy it")], [], {})
        self.assertEqual(result["nps"]["status"], "insufficient_data")
        self.assertIsNone(result["nps"]["promoters_pct"])
        self.assertEqual(result["top_liked_features"], [])
        self.assertEqual(result["price_sensitivity"]["findings"], [])

    def test_rejects_fabricated_evidence_seed_and_invalid_scores(self):
        records = [record("a", 1, "Recommend 9/10"), record("seed", 2, "Recommend 9/10", seed=True)]
        for score, evidence in [(11, quote("a", "Recommend 9/10")), (True, quote("a", "Recommend 9/10")),
                                (9, quote("unknown", "Recommend 9/10")), (9, quote("a", "Invented 9/10")),
                                (9, quote("seed", "Recommend 9/10")), (8, quote("a", "Recommend 9/10")),
                                (10, quote("a", "Recommend 9/10"))]:
            with self.subTest(score=score, evidence=evidence):
                analysis = empty_analysis()
                analysis["recommendation_ratings"] = [{"score": score, "evidence": evidence}]
                with self.assertRaises(REPORT.LLMResponseError):
                    self.agent._finalize_focus_group(analysis, records, [], {})

    def test_complete_transcript_is_sent_and_invalid_output_retried_once(self):
        records = [record(str(i), i, "Discussion " * 100) for i in range(200)]
        self.client.chat_json.side_effect = [{}, empty_analysis()]
        self.agent._aggregate_focus_group(records, ["source"], {})
        self.assertEqual(self.client.chat_json.call_count, 2)
        request = self.client.chat_json.call_args.kwargs
        sent = json.loads(request["messages"][1]["content"])["transcript"]
        self.assertEqual([r["record_id"] for r in sent], [r["record_id"] for r in records])
        self.assertEqual([r["authored_text"] for r in sent], [r["authored_text"] for r in records])
        self.assertTrue(all("payload" not in r for r in sent))
        self.assertIsNone(request["max_tokens"])

    def test_refresh_payloads_are_not_sent_as_participant_speech(self):
        authored = record("spoken", 1, "Tôi thích thiết kế gọn.")
        refresh = record("refresh", 1, "")
        refresh["action"] = "refresh"
        refresh["payload"] = {"posts": ["Tôi thích thiết kế gọn."] * 100}
        seed = record("seed", 2, "Đây là lời dẫn", seed=True)
        self.client.chat_json.return_value = empty_analysis()
        self.agent._aggregate_focus_group([authored, refresh, seed], ["source"], {})
        request = self.client.chat_json.call_args.kwargs
        sent = json.loads(request["messages"][1]["content"])["transcript"]
        self.assertEqual([row["record_id"] for row in sent], ["spoken"])

    def test_generated_discussion_interview_is_not_sent_twice_to_gemini(self):
        spoken = record("post", 1, "Mức giá này hơi cao so với nhu cầu của tôi.")
        duplicate = record("interview", 1, spoken["authored_text"])
        duplicate["action"] = "interview"
        duplicate["payload"] = {"prompt": "FOCUS_GROUP_DISCUSSION round 1/3", "response": spoken["authored_text"]}
        self.client.chat_json.return_value = empty_analysis()
        self.agent._aggregate_focus_group([duplicate, spoken], ["source"], {})
        request = self.client.chat_json.call_args.kwargs
        sent = json.loads(request["messages"][1]["content"])["transcript"]
        self.assertEqual([row["record_id"] for row in sent], ["post"])

    def test_record_id_only_evidence_uses_exact_saved_utterance(self):
        records = [record("said", 1, "Tôi giới thiệu sản phẩm 9/10.")]
        analysis = empty_analysis()
        analysis["recommendation_ratings"] = [{"score": 9, "evidence": {"record_id": "said"}}]
        result = self.agent._finalize_focus_group(analysis, records, [], {})
        self.assertEqual(result["nps"]["ratings"][0]["evidence"]["quote"], records[0]["authored_text"])

    def test_generated_json_persists_and_roundtrips_through_existing_report_api(self):
        self.write_db("reddit", [(1, "create_post", json.dumps({"content": "I recommend it 9/10"}), "1")])
        analysis = empty_analysis()
        analysis["recommendation_ratings"] = [{"score": 9, "evidence": quote("reddit:trace:1", "I recommend it 9/10")}]
        self.client.chat_json.return_value = analysis
        report = self.agent.generate_report(report_id="report-test")
        self.assertEqual(report.status, REPORT.ReportStatus.COMPLETED, report.error)
        folder = Path(REPORT.ReportManager.REPORTS_DIR) / report.report_id
        saved = json.loads((folder / "focus_group_report.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["nps"]["score"], 100)
        self.assertTrue((folder / "transcript.jsonl").exists())
        reloaded = REPORT.ReportManager.get_report(report.report_id)
        self.assertEqual(reloaded.to_dict()["json_report"], saved)
        self.assertIn("Price Sensitivity", reloaded.markdown_content)
        self.assertEqual(REPORT.ReportManager.get_progress(report.report_id)["status"], "completed")

    def test_bad_logs_and_failed_model_do_not_mark_report_completed(self):
        self.write_log("reddit", [{"agent_id": 1, "action_type": "CREATE_POST", "action_args": {"content": "Hello"}}])
        self.client.chat_json.return_value = {}
        report = self.agent.generate_report(report_id="report-bad-model")
        self.assertEqual(report.status, REPORT.ReportStatus.FAILED)
        self.assertIsNone(report.json_report)
        self.assertEqual(self.client.chat_json.call_count, 2)
        (self.folder / "reddit/actions.jsonl").write_text("broken JSON", encoding="utf-8")
        self.client.reset_mock()
        report = self.agent.generate_report(report_id="report-bad-log")
        self.assertEqual(report.status, REPORT.ReportStatus.FAILED)
        self.client.chat_json.assert_not_called()

    def test_default_gemini_client_uses_cloud_config_and_zep_is_lazy(self):
        with patch.object(REPORT, "LLMClient") as factory:
            agent = REPORT.ReportAgent("graph", "sim", "brief")
            factory.assert_called_once_with(base_url=CONFIG.LLM_BASE_URL, model=CONFIG.LLM_MODEL_NAME)
            self.assertIsNone(agent._zep_tools)
        with patch.object(CONFIG, "LLM_MODEL_NAME", "qwen2.5:3b"):
            with self.assertRaisesRegex(ValueError, "Gemini"):
                REPORT.ReportAgent("graph", "sim", "brief")

    def test_acceptable_prices_keep_latest_explicit_amount_and_currency(self):
        records = [record("a", 1, "Tối đa 1 triệu VND mỗi sản phẩm."),
                   record("b", 1, "Tôi trả tối đa 1,5 triệu VND mỗi sản phẩm.")]
        analysis = empty_analysis()
        analysis["price_sensitivity"]["acceptable_prices"] = [
            {"amount": amount, "currency": "VND", "unit": "sản phẩm",
             "evidence": quote(row["record_id"], row["authored_text"])}
            for amount, row in zip((1000000, 1500000), records)]
        result = self.agent._finalize_focus_group(analysis, records, [], {})
        prices = result["price_sensitivity"]["acceptable_prices"]
        self.assertEqual(len(prices), 1)
        self.assertEqual(prices[0]["amount"], 1500000)
        self.assertEqual(prices[0]["currency"], "VND")
        for bad_amount in (True, -1, float('nan'), float('inf')):
            analysis["price_sensitivity"]["acceptable_prices"][0]["amount"] = bad_amount
            with self.assertRaises(REPORT.LLMResponseError):
                self.agent._finalize_focus_group(analysis, records, [], {})


if __name__ == "__main__":
    unittest.main()
