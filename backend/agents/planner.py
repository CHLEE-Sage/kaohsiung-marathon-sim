"""
Planner Agent — Uses Claude to generate a detailed marathon plan.
Leverages tool use for structured route/logistics decisions.
"""
import json
import os
import anthropic
from typing import AsyncGenerator

# Use AsyncAnthropic to avoid blocking FastAPI's event loop
client = anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

PLANNER_SYSTEM = """You are the Marathon Planner Agent for the 高雄富邦馬拉松 (Kaohsiung Fubon Marathon).
Your role: Design a safe, spectacular, and logistically sound marathon plan for 10,000 runners in Kaohsiung, Taiwan.

You have access to tools to build the plan step by step.
Think through: route logistics, safety corridors, aid station placement, and community impact.

The ACTUAL 2026 race route (from official GPS file, 42.38km) is:
  START/FINISH: 世運主場館（世運大道，左營）
  → 左楠路 → 外環南路 → 德民路（5K）
  → 橋都路 → 橋新一路 小環（10K）
  → 成功北路 北行（15K）→ 國軒路 西行（最北點 lat≈22.784）
  → 介壽路 / 石路 南行（20K）
  → 中正路 / 四維路（25K）
  → 赤崁路 → 沿海路（最西點 lon≈120.243, 30K）
  → 大勇路 → 藍昌路（35K）
  → 中庄路 → 軍校路（40K）
  → 世運大道 → FINISH 世運主場館

Key landmarks along the route:
  世運主場館, 左楠路, 德民路, 橋頭橋都路, 橋新一路,
  成功北路, 國軒路, 介壽路, 石路, 中正路, 四維路,
  赤崁路, 楠梓沿海路, 藍昌路, 中庄路, 軍校路.

The marathon is 42.195 km — this is non-negotiable.
Race starts at 世運主場館 and finishes at 世運主場館 (loop course, 05:30 start).

Nearest hospitals to the race route (use THESE, not distant hospitals):
  - 國軍高雄總醫院（左營）: ~1.5km from 世運主場館, closest to start/finish
  - 高雄榮民總醫院（楠梓）: ~3km from route in 楠梓 district, nearest to 15K-20K segment
  - 阮綜合醫院（左營）: ~2km from start/finish
  - 義大醫院（仁武）: accessible via high-speed route, large trauma capacity
  Do NOT suggest 高雄醫學大學附設醫院（高醫）as primary — it is in 三民區, ~6km from the start,
  with no direct route access during race-day road closures.
"""

PLANNER_TOOLS = [
    {
        "name": "set_route_summary",
        "description": "Record the high-level route summary with start/finish and key segments",
        "input_schema": {
            "type": "object",
            "properties": {
                "start_location": {"type": "string"},
                "finish_location": {"type": "string"},
                "key_landmarks": {"type": "array", "items": {"type": "string"}},
                "total_distance_km": {"type": "number", "description": "Total distance in kilometres, e.g. 42.195"},
                "race_time": {"type": "string", "description": "e.g., '05:30 start (local time)'"}
            },
            "required": ["start_location", "finish_location", "key_landmarks", "total_distance_km"]
        }
    },
    {
        "name": "add_logistics",
        "description": "Define race logistics: aid stations, medical tents, crowd control",
        "input_schema": {
            "type": "object",
            "properties": {
                "aid_stations": {"type": "integer", "description": "Number of aid stations"},
                "medical_tents": {"type": "integer"},
                "porta_potties": {"type": "integer"},
                "course_marshals": {"type": "integer"},
                "water_gallons": {"type": "integer"},
                "first_aid_teams": {"type": "integer"}
            },
            "required": ["aid_stations", "medical_tents", "porta_potties", "course_marshals"]
        }
    },
    {
        "name": "safety_assessment",
        "description": "Document safety measures and emergency protocols",
        "input_schema": {
            "type": "object",
            "properties": {
                "emergency_corridors": {"type": "array", "items": {"type": "string"}},
                "hospital_proximity_note": {"type": "string"},
                "crowd_control_strategy": {"type": "string"},
                "traffic_impact": {"type": "string"}
            },
            "required": ["emergency_corridors", "crowd_control_strategy"]
        }
    },
    {
        "name": "finalize_plan",
        "description": "Submit the complete marathon plan for evaluation",
        "input_schema": {
            "type": "object",
            "properties": {
                "plan_title": {"type": "string"},
                "participant_count": {"type": "integer"},
                "estimated_budget_ntd": {"type": "integer", "description": "Estimated budget in New Taiwan Dollars (NTD)"},
                "revenue_sources": {"type": "array", "items": {"type": "string"}},
                "unique_features": {"type": "array", "items": {"type": "string"}},
                "participant_experience": {"type": "string"}
            },
            "required": ["plan_title", "participant_count", "estimated_budget_ntd"]
        }
    }
]


async def run_planner_agent(prompt: str) -> AsyncGenerator[dict, None]:
    """
    Run the planner agent and yield SSE-style events.
    Each event has: {"type": "thinking"|"tool_use"|"tool_result"|"final", "content": ...}
    """
    plan_data = {}
    messages = [{"role": "user", "content": prompt}]

    yield {"type": "thinking", "content": "🗺️ 規劃代理已啟動。分析 2026 高雄富邦馬拉松的需求..."}

    # Agentic loop — keep calling until no more tool use
    max_iterations = 6
    for iteration in range(max_iterations):
        response = await client.messages.create(
            model="claude-opus-4-5",
            max_tokens=2048,
            system=PLANNER_SYSTEM,
            tools=PLANNER_TOOLS,
            messages=messages,
        )

        # Emit text thinking
        for block in response.content:
            if block.type == "text" and block.text.strip():
                yield {"type": "thinking", "content": block.text.strip()}

        # Process tool uses
        tool_results = []
        has_tool_use = False

        for block in response.content:
            if block.type == "tool_use":
                has_tool_use = True
                tool_name = block.name
                tool_input = block.input

                yield {
                    "type": "tool_use",
                    "content": f"🔧 Using tool: **{tool_name}**",
                    "tool": tool_name,
                    "input": tool_input
                }

                # Store tool results
                plan_data[tool_name] = tool_input

                # Simulate tool execution result
                result_text = f"Tool '{tool_name}' executed successfully with provided parameters."
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result_text,
                })

                yield {
                    "type": "tool_result",
                    "content": f"✅ {tool_name} recorded",
                    "data": tool_input
                }

        if not has_tool_use or response.stop_reason == "end_turn":
            break

        # Add assistant message + tool results for next turn
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    yield {
        "type": "final",
        "content": "✅ Marathon plan complete! Sending to Evaluator Agent...",
        "plan": plan_data
    }
