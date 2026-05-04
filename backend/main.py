"""
Marathon Simulation Backend — FastAPI server
Orchestrates Planner → Evaluator → Simulator agents using Claude API.
Serves SSE streams for real-time agent updates to the frontend.
"""
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import AsyncGenerator

# Load .env file before anything else
from dotenv import load_dotenv
# Look for .env in the project root (one level up from backend/)
_env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=_env_path)
# Also try current directory as fallback
load_dotenv()

import anthropic
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

from route_data import LAS_VEGAS_ROUTE, AID_STATIONS, MEDICAL_TENTS, PORTA_POTTIES, FACILITIES, get_route_geojson, get_waypoints
from agents.planner import run_planner_agent
from agents.evaluator import run_evaluator_agent
from agents.simulator import run_simulator_agent

app = FastAPI(title="Marathon Simulation API", version="1.0.0")

# Allow all origins for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-memory state ──────────────────────────────────────────────────────────
_state = {
    "plan": None,
    "evaluation": None,
    "sim_params": None,
    "status": "idle"  # idle | planning | evaluating | simulating | ready
}


# ── Models ───────────────────────────────────────────────────────────────────
class PlanRequest(BaseModel):
    prompt: str = "規劃 2026 高雄富邦馬拉松，10,000 名跑者，起終點：世運主場館。官方 GPX 路線：世運大道→左楠路→德民路(5K)→橋都路→橋新一路(10K)→成功北路→國軒路(15K)→介壽路→石路(20K)→四維路(25K)→赤崁路→沿海路(30K)→藍昌路(35K)→軍校路(40K)→世運大道 FINISH。05:30 起跑，42.195公里，8個補給站。請規劃完整後勤與安全方案。"


# ── Helpers ───────────────────────────────────────────────────────────────────
def sse_event(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


async def sse_stream(generator: AsyncGenerator) -> AsyncGenerator[str, None]:
    """Wrap an async generator into SSE format."""
    try:
        async for event in generator:
            yield sse_event(event)
            await asyncio.sleep(0.05)  # small delay for smoother streaming
    except Exception as e:
        yield sse_event({"type": "error", "content": str(e)})
    finally:
        yield sse_event({"type": "done"})


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    return {
        "status": "ok",
        "api_key_set": bool(api_key),
        "api_key_prefix": api_key[:12] + "..." if len(api_key) > 12 else "(empty)",
        "simulation_status": _state["status"]
    }


@app.get("/api/test-claude")
async def test_claude():
    """Quick test to verify Claude API connection works."""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise HTTPException(400, "ANTHROPIC_API_KEY is not set in environment")
    try:
        aclient = anthropic.AsyncAnthropic(api_key=api_key)
        msg = await aclient.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=64,
            messages=[{"role": "user", "content": "Reply with exactly: API OK"}],
        )
        return {"status": "ok", "response": msg.content[0].text}
    except anthropic.AuthenticationError:
        raise HTTPException(401, "Invalid API key — check your ANTHROPIC_API_KEY")
    except Exception as e:
        raise HTTPException(500, f"Claude API error: {str(e)}")


@app.get("/api/route")
def get_route():
    """Return the full route data for the map."""
    return {
        "geojson": get_route_geojson(),
        "waypoints": get_waypoints(),
        "facilities": FACILITIES,          # 統一設施清單（含 services 類型）
        "aid_stations": AID_STATIONS,      # 向下相容
        "medical_tents": MEDICAL_TENTS,    # 向下相容
        "porta_potties": PORTA_POTTIES,    # 向下相容
        "total_waypoints": len(LAS_VEGAS_ROUTE),
        "start": {"lat": LAS_VEGAS_ROUTE[0][0], "lon": LAS_VEGAS_ROUTE[0][1]},
        "finish": {"lat": LAS_VEGAS_ROUTE[-1][0], "lon": LAS_VEGAS_ROUTE[-1][1]},
    }


@app.post("/api/plan")
async def plan_marathon(req: PlanRequest):
    """Stream Planner Agent output as SSE."""
    _state["status"] = "planning"
    _state["plan"] = None

    async def stream():
        plan_data = {}
        async for event in run_planner_agent(req.prompt):
            if event.get("type") == "final":
                plan_data = event.get("plan", {})
                _state["plan"] = plan_data
                _state["status"] = "planned"
            yield event

    return StreamingResponse(
        sse_stream(stream()),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/evaluate")
async def evaluate_plan():
    """Stream Evaluator Agent output as SSE."""
    if not _state.get("plan"):
        raise HTTPException(400, "No plan available. Run /api/plan first.")

    _state["status"] = "evaluating"
    _state["evaluation"] = None

    async def stream():
        eval_data = {}
        async for event in run_evaluator_agent(_state["plan"]):
            if event.get("type") == "evaluation_complete":
                eval_data = event
                _state["evaluation"] = event
                _state["status"] = "evaluated"
            yield event

    return StreamingResponse(
        sse_stream(stream()),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/simulate")
async def simulate():
    """Stream Simulator Agent output as SSE, then mark simulation ready."""
    if not _state.get("evaluation"):
        raise HTTPException(400, "No evaluation available. Run /api/evaluate first.")

    _state["status"] = "simulating"

    async def stream():
        async for event in run_simulator_agent(_state["plan"], _state["evaluation"]):
            if event.get("type") == "sim_ready":
                _state["sim_params"] = event.get("params", {})
                _state["status"] = "ready"
            yield event

    return StreamingResponse(
        sse_stream(stream()),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/sim-params")
def get_sim_params():
    """Return simulation parameters for the frontend runner animation."""
    if not _state.get("sim_params"):
        # Return defaults if no sim has run yet
        return {
            "runner_population": {
                "total_runners": 10000,
                "elite_pct": 1,
                "fast_pct": 9,
                "average_pct": 35,
                "recreational_pct": 40,
                "walker_pct": 15,
                "start_waves": 5
            },
            "pace_model": {
                "positive_split_pct": 78,
                "avg_slowdown_factor": 1.08,
                "aid_station_slowdown_sec": 20,
                "heat_penalty_pct": 3,
                "fatigue_onset_mile": 18,
                "wall_probability": 0.15
            },
            "race_events": {
                "dnf_rate": 0.025,
                "wave_interval_minutes": 3,
                "temperature_f": 72,
                "spectator_zones": ["駁二藝術特區", "85大樓廣場", "蓮池潭", "高雄巨蛋", "夢時代"],
                "congestion_miles": [0.5, 1.0, 13.1]
            },
            "thought_bubbles": {
                "early_thoughts": [
                    "高雄的早晨好美！愛河在晨光中閃閃發光 🌅",
                    "配速完美，感覺狀態超好！",
                    "駁二的藝術裝置好酷，可惜不能停下來欣賞",
                    "Why did I wake up at 4AM for this?! 😂",
                    "Training paid off! 85大樓就在前方！"
                ],
                "mid_thoughts": [
                    "好，專注。一步一步來。",
                    "Is 夢時代 really worth this detour?! 😅",
                    "我的股四頭肌開始說話了……",
                    "衛武營好壯觀！音樂加油！",
                    "補給站在哪裡？！🥤"
                ],
                "late_thoughts": [
                    "這個主意很糟糕。但又很壯觀。",
                    "蓮池潭到了…龍虎塔保佑我！🐉🐯",
                    "看得到終點了！我看得到了！",
                    "我的雙腿已經正式提出離婚申請。",
                    "永遠不跑了。（明年再說）"
                ],
                "finish_thoughts": [
                    "我做到了！！🏆🎉",
                    "獎牌在哪？還有食物。主要是食物。",
                    "高雄，你這個美麗的怪物。",
                    "Call the 醫療站. Wait, I'm fine. 我覺得。"
                ]
            }
        }
    return _state["sim_params"]


@app.get("/api/state")
def get_state():
    return {
        "status": _state["status"],
        "has_plan": _state["plan"] is not None,
        "has_evaluation": _state["evaluation"] is not None,
        "has_sim_params": _state["sim_params"] is not None,
        "evaluation_score": _state["evaluation"].get("overall_score") if _state["evaluation"] else None,
        "evaluation_passed": _state["evaluation"].get("passed") if _state["evaluation"] else None,
    }


@app.post("/api/reset")
def reset():
    _state["plan"] = None
    _state["evaluation"] = None
    _state["sim_params"] = None
    _state["status"] = "idle"
    return {"status": "reset"}


# ── Serve frontend ────────────────────────────────────────────────────────────
frontend_path = Path(__file__).parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"\n🏃 Marathon Simulation Server starting on http://localhost:{port}")
    print(f"   API docs: http://localhost:{port}/docs")
    print(f"   Frontend: http://localhost:{port}/")
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
