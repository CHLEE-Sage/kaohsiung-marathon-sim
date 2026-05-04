"""
Simulator Agent — Uses Claude to define realistic runner behavior parameters.
The actual animation runs in the frontend based on these parameters.
"""
import json
import os
import anthropic
from typing import AsyncGenerator

client = anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

SIMULATOR_SYSTEM = """You are the Simulation Controller Agent for the 高雄國際馬拉松 (Kaohsiung International Marathon).

Your role: Define realistic race simulation parameters based on sports science and marathon data.
Use the tools to configure the simulation environment:
- Runner population distribution (pace groups, age groups)
- Physics model (fatigue curve, pacing strategy)
- Environmental factors (Kaohsiung morning heat & humidity, harbour breeze effect)
- Key race events (start wave, DNF rate, aid station slowdowns)

Known facts to incorporate:
- 78% of marathon runners slow down in the second half (positive split)
- Average marathon finish time: 4:30-5:00 for mass events
- DNF rate: ~2-3% for large city marathons
- Aid station dwell time: 15-30 seconds average
- Crowd congestion at start: runners spread out over first 2 miles
- Kaohsiung marathon typically held in January/February; mild weather ~22°C, 70% humidity
- 2026 route goes NORTH from 世運主場館 through 楠梓/橋頭, NOT south through city centre
- Key landmarks on the 2026 north route: 橋頭早晨 (turnaround ~22km), 國軒路最北點 (17.4km), 沿海路海風 (27-30km), 藍昌路35K撞牆點, 軍校路最後衝刺 (40K), 世運主場館終點
"""

SIMULATOR_TOOLS = [
    {
        "name": "set_runner_population",
        "description": "Define the distribution of runner speeds and types",
        "input_schema": {
            "type": "object",
            "properties": {
                "total_runners": {"type": "integer"},
                "elite_pct": {"type": "number", "description": "% finishing under 3:00"},
                "fast_pct": {"type": "number", "description": "% finishing 3:00-3:45"},
                "average_pct": {"type": "number", "description": "% finishing 3:45-4:30"},
                "recreational_pct": {"type": "number", "description": "% finishing 4:30-6:00"},
                "walker_pct": {"type": "number", "description": "% walk/jogging 6:00+"},
                "start_waves": {"type": "integer", "description": "Number of start waves"}
            },
            "required": ["total_runners", "start_waves"]
        }
    },
    {
        "name": "set_pace_model",
        "description": "Configure the physics/fatigue model for runner pace",
        "input_schema": {
            "type": "object",
            "properties": {
                "positive_split_pct": {"type": "number", "description": "% runners who slow in 2nd half"},
                "avg_slowdown_factor": {"type": "number", "description": "2nd half / 1st half pace ratio, e.g. 1.08"},
                "aid_station_slowdown_sec": {"type": "number"},
                "heat_penalty_pct": {"type": "number", "description": "% speed reduction from heat"},
                "fatigue_onset_mile": {"type": "number", "description": "Mile at which fatigue becomes significant"},
                "wall_probability": {"type": "number", "description": "Probability of 'hitting the wall' for avg runners"}
            },
            "required": ["positive_split_pct", "avg_slowdown_factor"]
        }
    },
    {
        "name": "set_race_events",
        "description": "Define notable race events and conditions",
        "input_schema": {
            "type": "object",
            "properties": {
                "dnf_rate": {"type": "number", "description": "Did-not-finish rate"},
                "wave_interval_minutes": {"type": "number"},
                "spectator_zones": {"type": "array", "items": {"type": "string"}},
                "entertainment_stops": {"type": "array", "items": {"type": "string"}},
                "temperature_f": {"type": "number", "description": "Race-time temperature"},
                "congestion_miles": {"type": "array", "items": {"type": "number"}}
            },
            "required": ["dnf_rate", "wave_interval_minutes"]
        }
    },
    {
        "name": "configure_thought_bubbles",
        "description": "Set up inner-thought messages for runners at various race stages",
        "input_schema": {
            "type": "object",
            "properties": {
                "early_thoughts": {"type": "array", "items": {"type": "string"}, "description": "Miles 1-8"},
                "mid_thoughts": {"type": "array", "items": {"type": "string"}, "description": "Miles 9-18"},
                "late_thoughts": {"type": "array", "items": {"type": "string"}, "description": "Miles 19-26"},
                "finish_thoughts": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["early_thoughts", "mid_thoughts", "late_thoughts"]
        }
    }
]


async def run_simulator_agent(plan: dict, evaluation: dict) -> AsyncGenerator[dict, None]:
    """Run the simulator configuration agent and yield events."""
    sim_params = {}

    yield {"type": "thinking", "content": "🏃 Simulator Agent activated. Configuring race simulation parameters..."}

    overall_score = evaluation.get("overall_score", 80)
    passed = evaluation.get("passed", True)

    prompt = f"""Configure a realistic race simulation for the 2026 高雄富邦馬拉松.

Plan summary: {json.dumps(plan.get('finalize_plan', {}), indent=2)}
Evaluation: Overall score {overall_score}/100, Passed: {passed}

Official GPX route (42.38 km, 164 waypoints):
  START 世運主場館 → 左楠路 → 德民路(5K) → 橋都路 → 橋新一路(10K)
  → 成功北路(15K) → 國軒路 → 石路(20K) → 四維路(25K)
  → 沿海路(30K) → 藍昌路(35K) → 軍校路(40K) → FINISH 世運主場館
  10,000 runners, 05:30 start, 8 aid stations.

Define all simulation parameters using your tools. Be specific and realistic.
Include funny/authentic runner thought bubbles in Traditional Chinese and English reflecting:
(橋頭早晨, 國軒路最北點爬坡, 沿海路海風, 藍昌路35K撞牆, 軍校路最後衝刺, 世運主場館終點線)."""

    messages = [{"role": "user", "content": prompt}]

    max_iterations = 6
    for iteration in range(max_iterations):
        response = await client.messages.create(
            model="claude-opus-4-5",
            max_tokens=2500,
            system=SIMULATOR_SYSTEM,
            tools=SIMULATOR_TOOLS,
            messages=messages,
        )

        for block in response.content:
            if block.type == "text" and block.text.strip():
                yield {"type": "thinking", "content": block.text.strip()}

        tool_results = []
        has_tool_use = False

        for block in response.content:
            if block.type == "tool_use":
                has_tool_use = True
                tool_name = block.name
                tool_input = block.input
                sim_params[tool_name] = tool_input

                yield {
                    "type": "sim_config",
                    "tool": tool_name,
                    "data": tool_input,
                    "content": f"⚙️ Configured: **{tool_name.replace('_', ' ').title()}**"
                }

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": f"Simulation parameter '{tool_name}' set successfully."
                })

        if not has_tool_use or response.stop_reason == "end_turn":
            break

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    yield {
        "type": "sim_ready",
        "params": sim_params,
        "content": "🚀 Simulation configured! Starting race..."
    }
