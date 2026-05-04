"""
Evaluator Agent — Scores the marathon plan on 7 criteria using Claude.
Returns structured scores and actionable feedback.
"""
import json
import os
import anthropic
from typing import AsyncGenerator

client = anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

EVALUATOR_SYSTEM = """You are the Evaluator Agent — the strict quality judge for the 高雄國際馬拉松 plan.

You evaluate marathon plans across 7 criteria. Be rigorous, fair, and specific.
Pass threshold: overall score >= 85 AND no high-severity findings.

Scoring per criterion (0-100):
1. safety_compliance (20% weight) — Emergency access, crowd safety, hospital proximity (高雄榮總, 高醫)
2. community_impact (15% weight) — Traffic disruption on 中山路 / 五福路, community engagement, inclusivity
3. logistics_completeness (20% weight) — 補給站, 醫療站, timing chips, marshals
4. financial_viability (15% weight) — Budget balance, revenue sources (registration, sponsorship, tourism)
5. participant_experience (15% weight) — Scenic landmarks (愛河, 85大樓, 蓮池潭, 西子灣), night ambiance
6. intent_alignment (10% weight) — Kaohsiung city match, harbour city theme, scale match
7. distance_compliance (5% weight) — Must be exactly 26.2 miles (42.195 km)

Use the score_criterion tool for each criterion, then finalize_evaluation with the overall result.
"""

EVALUATOR_TOOLS = [
    {
        "name": "score_criterion",
        "description": "Score a single evaluation criterion with justification",
        "input_schema": {
            "type": "object",
            "properties": {
                "criterion": {
                    "type": "string",
                    "enum": ["safety_compliance", "community_impact", "logistics_completeness",
                             "financial_viability", "participant_experience", "intent_alignment",
                             "distance_compliance"]
                },
                "score": {"type": "number", "minimum": 0, "maximum": 100},
                "severity": {"type": "string", "enum": ["pass", "low", "medium", "high"]},
                "justification": {"type": "string"},
                "suggestions": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["criterion", "score", "severity", "justification"]
        }
    },
    {
        "name": "finalize_evaluation",
        "description": "Submit the final evaluation with overall score and pass/fail",
        "input_schema": {
            "type": "object",
            "properties": {
                "overall_score": {"type": "number", "minimum": 0, "maximum": 100},
                "passed": {"type": "boolean"},
                "summary": {"type": "string"},
                "top_improvements": {"type": "array", "items": {"type": "string"}, "maxItems": 5}
            },
            "required": ["overall_score", "passed", "summary"]
        }
    }
]

CRITERION_WEIGHTS = {
    "safety_compliance": 0.20,
    "community_impact": 0.15,
    "logistics_completeness": 0.20,
    "financial_viability": 0.15,
    "participant_experience": 0.15,
    "intent_alignment": 0.10,
    "distance_compliance": 0.05,
}


async def run_evaluator_agent(plan: dict) -> AsyncGenerator[dict, None]:
    """Run the evaluator agent and yield events."""
    scores = {}
    findings = []

    plan_text = json.dumps(plan, indent=2)
    prompt = f"""Evaluate this 高雄國際馬拉松 plan across all 7 criteria:

PLAN DATA:
{plan_text}

The route passes through real Kaohsiung landmarks: 高雄車站 → 愛河 → 駁二 → 西子灣 → 高雄港 → 85大樓
→ 夢時代 → 衛武營 → 鳳山 → 高雄巨蛋 → 蓮池潭龍虎塔 → 左營 → 返回高雄車站.
Total distance: 26.2 miles (42.195 km). Participant count: 10,000 runners. Race starts at 06:00 AM."""

    yield {"type": "thinking", "content": "⚖️ Evaluator Agent activated. Beginning systematic quality assessment..."}

    messages = [{"role": "user", "content": prompt}]

    max_iterations = 10
    for iteration in range(max_iterations):
        response = await client.messages.create(
            model="claude-opus-4-5",
            max_tokens=3000,
            system=EVALUATOR_SYSTEM,
            tools=EVALUATOR_TOOLS,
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

                if tool_name == "score_criterion":
                    criterion = tool_input["criterion"]
                    score = tool_input["score"]
                    scores[criterion] = score

                    icon = "✅" if score >= 80 else "⚠️" if score >= 60 else "❌"
                    yield {
                        "type": "score",
                        "criterion": criterion,
                        "score": score,
                        "severity": tool_input.get("severity", "low"),
                        "justification": tool_input.get("justification", ""),
                        "suggestions": tool_input.get("suggestions", []),
                        "content": f"{icon} **{criterion.replace('_', ' ').title()}**: {score:.0f}/100"
                    }
                    findings.append(tool_input)

                elif tool_name == "finalize_evaluation":
                    # Compute weighted score
                    weighted = sum(
                        scores.get(c, 50) * w for c, w in CRITERION_WEIGHTS.items()
                    )
                    passed = weighted >= 85 and not any(
                        f.get("severity") == "high" for f in findings
                    )

                    yield {
                        "type": "evaluation_complete",
                        "overall_score": round(weighted, 1),
                        "passed": passed,
                        "scores": scores,
                        "findings": findings,
                        "summary": tool_input.get("summary", ""),
                        "improvements": tool_input.get("top_improvements", []),
                        "content": f"{'🏆 PASSED' if passed else '⛔ NEEDS REVISION'} — Overall Score: {weighted:.1f}/100"
                    }

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": f"Recorded: {tool_name}"
                })

        if not has_tool_use or response.stop_reason == "end_turn":
            break

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    yield {"type": "final", "content": "✅ Evaluation complete. Passing to Simulator Agent..."}
