"""Run with: python -m unittest discover -s tests -p test_focus_group_runtime.py"""

import ast
import asyncio
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import focus_group_runtime as runtime


class FocusGroupTests(unittest.TestCase):
    def run_immediate_coroutine(self, coroutine):
        # The fake env.step has no I/O. Drive it without a Windows event loop,
        # whose socketpair requires loopback access in restricted environments.
        with self.assertRaises(StopIteration) as completed:
            coroutine.send(None)
        return completed.exception.value

    def test_all_three_stages_in_order_for_uneven_round_counts(self):
        for count in (3, 4, 5, 10, 144):
            ids = [runtime.stage_for_round(i, count)[0] for i in range(count)]
            self.assertEqual(list(dict.fromkeys(ids)), [stage[0] for stage in runtime.STAGES])
            sizes = [ids.count(stage[0]) for stage in runtime.STAGES]
            self.assertLessEqual(max(sizes) - min(sizes), 1)
        for count in (0, 1, 2, True):
            with self.assertRaises(ValueError):
                runtime.validate_round_count(count)

    def test_cloud_settings_cannot_be_used_as_fallback(self):
        with patch.dict(os.environ, {
            "LLM_BASE_URL": "https://cloud.example/v1", "LLM_API_KEY": "cloud-secret",
            "LLM_MODEL_NAME": "cloud-model", "LLM_BOOST_BASE_URL": "https://boost.example/v1",
        }, clear=True):
            with self.assertRaisesRegex(ValueError, "LOCAL_LLM_BASE_URL"):
                runtime.local_model_settings()
            os.environ["LOCAL_LLM_BASE_URL"] = "http://localhost:11434"
            self.assertEqual(runtime.local_model_settings(), {
                "url": "http://localhost:11434/v1", "api_key": "ollama", "model_type": "qwen2.5:3b",
            })

    def test_model_factory_receives_explicit_local_settings(self):
        factory = Mock()
        modules = {
            "camel": types.ModuleType("camel"),
            "camel.models": types.SimpleNamespace(ModelFactory=factory),
            "camel.types": types.SimpleNamespace(ModelPlatformType=types.SimpleNamespace(OPENAI_COMPATIBLE_MODEL="compatible")),
        }
        with patch.dict(sys.modules, modules), patch.dict(os.environ, {
            "LOCAL_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
            "LOCAL_LLM_MODEL_NAME": "qwen2.5:3b", "LOCAL_LLM_API_KEY": "local-key",
        }, clear=True):
            runtime.create_local_model()
        factory.create.assert_called_once_with(
            model_platform="compatible", model_type="qwen2.5:3b",
            url="http://127.0.0.1:11434/v1", api_key="local-key",
        )

    def test_phase_prompts_include_brief_and_handle_missing_price(self):
        config = {"simulation_requirement": "A compact coffee maker", "core_features": ["Timer"]}
        self.assertIn("A compact coffee maker", runtime.brief_prompt(config))
        self.assertIn("Timer", runtime.brief_prompt(config))
        self.assertNotIn("A compact coffee maker", runtime.stage_prompt(config, 0, 3))
        self.assertIn("If no price is supplied", runtime.stage_prompt(config, 2, 3))
        self.assertNotIn("NPS: X/10", runtime.stage_prompt(config, 2, 3))
        config["proposed_price"] = "2,000,000 VND"
        self.assertIn("2,000,000 VND", runtime.brief_prompt(config))

    def test_rounds_preserve_memory_and_use_sequential_rotating_turns(self):
        message_factory = types.SimpleNamespace(make_user_message=lambda **kw: kw)
        modules = {
            "camel": types.ModuleType("camel"),
            "camel.messages": types.SimpleNamespace(BaseMessage=message_factory),
            "camel.types": types.SimpleNamespace(OpenAIBackendRole=types.SimpleNamespace(USER="user")),
            "oasis": types.SimpleNamespace(
                ActionType=types.SimpleNamespace(CREATE_POST="create_post"),
                ManualAction=lambda action_type, action_args: types.SimpleNamespace(
                    action_type=action_type, action_args=action_args,
                ),
            ),
        }
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            db_path = Path(temp) / "room.db"
            with closing(sqlite3.connect(db_path)) as conn, conn:
                conn.execute("CREATE TABLE post (post_id INTEGER PRIMARY KEY, user_id INTEGER, content TEXT, quote_content TEXT)")
            calls, metrics = [], []
            participants = []
            for i in range(3):
                agent = Mock()
                agent.agent_id = i

                async def interview(prompt, agent_id=i):
                    calls.append((agent_id, prompt))
                    return {"content": f"Persona {agent_id} gives a substantive opinion.", "success": True}

                agent.perform_interview = interview
                participants.append((i, agent))
            async def step(batch):
                self.assertEqual(len(batch), 1)
                agent, action = next(iter(batch.items()))
                self.assertEqual(action.action_type, "create_post")
                with closing(sqlite3.connect(db_path)) as conn, conn:
                    conn.execute("INSERT INTO post (user_id, content) VALUES (?, ?)",
                                 (agent.agent_id, action.action_args["content"]))

            env = types.SimpleNamespace(
                agent_graph=types.SimpleNamespace(get_agents=lambda: participants),
                platform=types.SimpleNamespace(db_path=str(db_path)),
                llm_semaphore=asyncio.Semaphore(1),
                step=step,
            )
            with patch.dict(sys.modules, modules):
                for round_num in range(3):
                    self.assertEqual(self.run_immediate_coroutine(runtime.run_discussion_round(
                        env, {"product_description": "Mini Brew"}, round_num, 3, on_turn=metrics.append,
                    )), 3)
                self.assertEqual(self.run_immediate_coroutine(
                    runtime.run_discussion_round(env, {}, 0, 3, should_stop=lambda: True)
                ), 0)
            self.assertEqual([agent_id for agent_id, _ in calls], [0, 1, 2, 1, 2, 0, 2, 0, 1])
            self.assertIn("Persona 0 gives", calls[1][1])
            self.assertEqual(len(metrics), 9)
            self.assertTrue(all(m["published"] == 1 and m["model_seconds"] >= 0 for m in metrics))
            with closing(sqlite3.connect(db_path)) as conn, conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM post").fetchone()[0], 9)
            for _, agent in participants:
                self.assertEqual(agent.update_memory.call_count, 4)
                self.assertEqual(sum("Mini Brew" in c.args[0]["content"] for c in agent.update_memory.call_args_list), 1)
                agent.reset.assert_not_called()
            async def empty(_prompt):
                return {"content": "", "success": True}
            participants[0][1].perform_interview = empty
            with patch.dict(sys.modules, modules), self.assertRaisesRegex(RuntimeError, "usable discussion"):
                self.run_immediate_coroutine(runtime.run_discussion_round(env, {}, 0, 3))
            with closing(sqlite3.connect(db_path)) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM post").fetchone()[0], 9)

    def test_room_context_is_bounded(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / "room.db"
            with closing(sqlite3.connect(path)) as conn, conn:
                conn.execute("CREATE TABLE post (post_id INTEGER PRIMARY KEY, user_id INTEGER, content TEXT, quote_content TEXT)")
                conn.executemany("INSERT INTO post (user_id, content) VALUES (1, ?)",
                                 [(str(i) * 800,) for i in range(8)])
            posts = runtime.recent_room_posts(path)
            self.assertEqual(len(posts), 6)
            self.assertEqual(len(posts[-1]["text"]), 700)
            self.assertTrue(posts[0]["text"].startswith("2"))

    def test_survey_interviews_each_persona_once_and_allows_no_score(self):
        actions = []
        participants = [(i, Mock()) for i in range(3)]

        class ManualAction:
            def __init__(self, action_type, action_args):
                self.action_type = action_type
                self.action_args = action_args

        async def step(batch):
            self.assertEqual(len(batch), 1)
            actions.append(next(iter(batch.items())))

        env = types.SimpleNamespace(agent_graph=types.SimpleNamespace(get_agents=lambda: participants), step=step)
        modules = {"oasis": types.SimpleNamespace(
            ActionType=types.SimpleNamespace(INTERVIEW="interview"), ManualAction=ManualAction,
        )}
        with patch.dict(sys.modules, modules):
            count = self.run_immediate_coroutine(runtime.run_nps_survey(env, {"product_name": "Mini Brew"}))
            stopped = self.run_immediate_coroutine(runtime.run_nps_survey(
                env, {}, should_stop=lambda: True,
            ))
        self.assertEqual((count, stopped), (3, 0))
        self.assertEqual([agent for agent, _ in actions], [agent for _, agent in participants])
        for _, action in actions:
            self.assertEqual(action.action_type, "interview")
            self.assertIn("0–10", action.action_args["prompt"])
            self.assertIn("Chưa thể chấm điểm", action.action_args["prompt"])
            self.assertIn("Mini Brew", action.action_args["prompt"])

    def test_every_script_entry_point_uses_local_factory_and_shared_loop(self):
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        for name in ("run_twitter_simulation.py", "run_reddit_simulation.py", "run_parallel_simulation.py"):
            tree = ast.parse((scripts / name).read_text(encoding="utf-8"))
            factory = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in {"create_model", "_create_model"})
            self.assertIn("create_local_model", ast.unparse(factory))
            self.assertNotIn("os.environ", ast.unparse(factory))
            loops = [n for n in ast.walk(tree) if isinstance(n, ast.For) and ast.unparse(n.target) == "round_num"]
            self.assertTrue(loops)
            for loop in loops:
                self.assertIn("run_discussion_round", ast.unparse(loop))
            self.assertIn("run_nps_survey", ast.unparse(tree))


if __name__ == "__main__":
    unittest.main()
