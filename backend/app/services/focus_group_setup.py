"""Adapt a structured product brief to the existing OASIS Focus Group runtime."""

import json
import math
import os

from .oasis_profile_generator import OasisAgentProfile
from .simulation_config_generator import (
    AgentActivityConfig,
    EventConfig,
    PlatformConfig,
    SimulationParameters,
    TimeSimulationConfig,
)


DEFAULT_PERSONA_COUNT = 12
MIN_STATEMENTS_PER_ROOM = 144  # 72 rounds × 2 participants in the legacy run.


def parse_product_brief(document_text: str, simulation_requirement: str = ""):
    """Find the JSON submitted by the four-field product form, if present."""
    decoder = json.JSONDecoder()
    for source in (document_text or "", simulation_requirement or ""):
        for index, character in enumerate(source):
            if character != "{":
                continue
            try:
                value, _ = decoder.raw_decode(source[index:])
            except json.JSONDecodeError:
                continue
            if (isinstance(value, dict) and
                    isinstance(value.get("product_description"), str) and value["product_description"].strip() and
                    isinstance(value.get("target_customers"), str) and value["target_customers"].strip()):
                brief = {
                    "product_name": value.get("product_name", ""),
                    "product_description": value["product_description"].strip(),
                    "target_customers": value["target_customers"].strip(),
                    "proposed_price": value.get("proposed_price"),
                }
                if "market_reports" in value:
                    brief["market_reports"] = value["market_reports"]
                return brief
    return None


def focus_group_rounds(persona_count: int) -> int:
    """Preserve at least the previous absolute statement budget per room."""
    if not 10 <= persona_count <= 15:
        raise ValueError("Focus Group requires 10–15 personas")
    rounds = math.ceil(MIN_STATEMENTS_PER_ROOM / persona_count)
    return max(3, 3 * math.ceil(rounds / 3))


def persona_profiles(personas):
    """Map validated PersonaService output to OASIS profiles without extra LLM calls."""
    profiles = []
    for index, persona in enumerate(personas):
        habits = "; ".join(persona["shopping_habits"])
        pains = "; ".join(persona["pain_points"])
        summary = (
            f"{persona['name']}, {persona['age']} tuổi. "
            f"Thu nhập: {persona['income_level']}. "
            f"Thói quen mua sắm: {habits}. "
            f"Khả năng sử dụng công nghệ: {persona['tech_savviness']}. "
            f"Khó khăn và nhu cầu: {pains}."
        )
        profiles.append(OasisAgentProfile(
            user_id=index,
            user_name=f"focus_persona_{index}",
            name=persona["name"],
            age=persona["age"],
            bio=f"{persona['name']}, {persona['age']} tuổi; {persona['income_level']}",
            persona=summary,
            country="Việt Nam",
            source_entity_type="FocusGroupPersona",
        ))
    return profiles


def focus_group_parameters(state, simulation_requirement: str, profiles):
    """Replace unused social activity scheduling with a three-stage discussion budget."""
    count = len(profiles)
    rounds = focus_group_rounds(count)
    return SimulationParameters(
        simulation_id=state.simulation_id,
        project_id=state.project_id,
        graph_id=state.graph_id,
        simulation_requirement=simulation_requirement,
        time_config=TimeSimulationConfig(
            total_simulation_hours=rounds,
            minutes_per_round=60,
            agents_per_hour_min=1,
            agents_per_hour_max=count,
        ),
        agent_configs=[
            AgentActivityConfig(
                agent_id=profile.user_id,
                entity_uuid=f"{state.simulation_id}:persona:{profile.user_id}",
                entity_name=profile.name,
                entity_type="FocusGroupPersona",
                activity_level=1.0,
                posts_per_hour=1.0,
                comments_per_hour=0.0,
                active_hours=list(range(24)),
                response_delay_min=0,
                response_delay_max=0,
            )
            for profile in profiles
        ],
        event_config=EventConfig(),
        twitter_config=PlatformConfig(platform="twitter") if state.enable_twitter else None,
        reddit_config=PlatformConfig(platform="reddit") if state.enable_reddit else None,
        llm_model=os.environ.get("LOCAL_LLM_MODEL_NAME", "qwen2.5:3b"),
        llm_base_url=os.environ.get("LOCAL_LLM_BASE_URL", ""),
        generation_reasoning=(
            f"Focus Group: {count} synthetic personas, {rounds} rounds in three stages; "
            f"at least {count * rounds} participant statements per room."
        ),
    )
