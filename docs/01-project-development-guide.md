# 高雄富邦馬拉松模擬器 — 專案開發指南

> 從零到完成的完整步驟手冊

---

## 一、專案概覽

### 目標
建立一個多代理 AI 系統，模擬 10,000 名跑者參加 2026 高雄富邦馬拉松的全程動態，並以互動地圖視覺化呈現。

### 技術架構

```
前端 (HTML/JS/Leaflet.js)
        ↕ SSE 串流
後端 (Python FastAPI)
        ↕ Anthropic API
三個 Claude Agent:
  Planner → Evaluator → Simulator
```

### 資料夾結構

```
marathon-sim/
├── backend/
│   ├── main.py              # FastAPI 伺服器 + SSE 路由
│   ├── route_data.py        # GPX 路線座標
│   └── agents/
│       ├── planner.py       # 規劃代理
│       ├── evaluator.py     # 評估代理
│       └── simulator.py     # 模擬設定代理
├── frontend/
│   └── index.html           # 單頁應用（地圖 + UI）
├── docs/                    # 本文件所在位置
├── .env                     # API 金鑰
├── requirements.txt
└── start.sh
```

---

## 二、規劃階段

### 2.1 確認需求

在動手寫程式前，先確認以下問題：

| 問題 | 答案 |
|------|------|
| 起終點在哪？ | 世運主場館（世運大道，左營）|
| 路線來源？ | 官方 GPX 檔案（最可靠）|
| 幾名跑者？ | 10,000 名（前端顯示 150 個代表點）|
| 起跑時間？ | 05:30 |
| AI 做什麼？ | 規劃 → 評估 → 設定模擬參數 |
| 地圖套件？ | Leaflet.js（免費，無需 API 金鑰）|

### 2.2 路線資料策略（最重要的決策）

**原則：先確認路線，再開始其他一切。**

路線是整個系統的基礎。若路線錯誤，所有顯示、代理 prompt、統計數字都會跟著錯。

推薦的路線資料優先順序：

```
1. 官方 GPX 檔案          ← 最佳，直接使用
2. Strava / Garmin 公開路線
3. OpenStreetMap Nominatim API 查詢
4. 手動對照官方路線圖估算  ← 最差，容易出錯
```

本專案最終使用：`20260111.gpx`（164 個追蹤點，42.38km）

---

## 三、實作階段

### 3.1 環境建置

```bash
# 建立 .env 檔案
echo "ANTHROPIC_API_KEY=sk-ant-api03-..." > .env
echo "PORT=8000" >> .env

# 安裝套件
pip install fastapi uvicorn anthropic python-dotenv httpx pydantic
```

### 3.2 後端建置順序

#### 步驟 1：路線資料（route_data.py）

先寫這個，其他都依賴它。

```python
# 解析 GPX
import xml.etree.ElementTree as ET
tree = ET.parse('官方路線.gpx')
# 取出所有 trkpt，驗證：
#   - 總距離是否約 42km
#   - 起終點是否在世運主場館附近 (lat≈22.700, lon≈120.295)
#   - 路線方向是否往北（橋頭）而非往南（西子灣）
```

**驗證重點：**

```python
# 執行這個驗證腳本再繼續
print(f"總距離: {total_km:.2f}km")           # 應約 42.2km
print(f"起點: {coords[0]}")                   # 應約 [22.700, 120.295]
print(f"終點: {coords[-1]}")                  # 應約 [22.703, 120.295]
print(f"最北點: {max(lats):.4f}")             # 應約 22.784（國軒路）
print(f"起終點距離: {start_end_gap:.0f}m")    # 應 < 500m
```

#### 步驟 2：FastAPI 伺服器（main.py）

```python
# 最小可運作版本
@app.get("/api/route")
def get_route():
    return {"waypoints": get_waypoints(), "aid_stations": AID_STATIONS}

@app.get("/api/health")
def health():
    return {"status": "ok", "api_key_set": bool(os.environ.get("ANTHROPIC_API_KEY"))}
```

先確認 `/api/health` 和 `/api/route` 正常回應，再繼續。

#### 步驟 3：Agent 設計

每個 Agent 的設計重點：

**Planner Agent**
- System prompt 必須包含**正確的路線描述**
- 工具欄位用公里（`total_distance_km`），非英里
- 預算用台幣（`estimated_budget_ntd`），非美元
- 起跑時間範例：`05:30 start (local time)`

**Evaluator Agent**
- 評分標準要明確（安全性、後勤、體驗各佔幾分）
- 要輸出 `overall_score` 和 `passed` 給下一個 Agent 用

**Simulator Agent**
- 輸出的 JSON 要真正被前端使用（避免「裝飾性 Agent」）
- 波次數量、速度倍率、疲勞模型都應由 Agent 決定

#### 步驟 4：SSE 串流

```python
async def sse_stream(generator):
    async for event in generator:
        yield f"data: {json.dumps(event)}\n\n"
        await asyncio.sleep(0.05)
    yield f"data: {json.dumps({'type': 'done'})}\n\n"
```

注意：最後一個 chunk 有時會卡在緩衝區，需要在前端用 `processSSELines()` 在串流結束時強制處理剩餘資料。

### 3.3 前端建置順序

#### 步驟 1：地圖初始化

```javascript
// 中心點設在路線邊界框的中央
const map = L.map('map').setView([22.739, 120.281], 11);
// 衛星圖層
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}').addTo(map);
```

#### 步驟 2：載入路線

```javascript
async function loadRoute() {
  const res = await fetch('/api/route');
  routeData = await res.json();
  drawRoute();
  // 驗證：路線應從左營延伸至橋頭再回來
}
```

#### 步驟 3：Runner 動畫

關鍵設計原則：
- **所有 runner 從 `progress = 0` 開始**（不要預設 startDelay）
- **波次起跑**：wave 0 立即出發，其後每波間隔 N 分鐘的模擬時間
- **速度倍率**從 Agent 的 `sim_params` 讀取，不要 hardcode
- **疲勞模型**：18km 後依 `slowdown_factor` 逐漸降速

#### 步驟 4：UI 控制流程

```
[Plan] → 等待 SSE done
[Evaluate] → 等待 SSE done → 顯示評分
[Simulate] → 等待 SSE done → 啟用 [Start Race]
[Start Race] → requestAnimationFrame 動畫
```

---

## 四、測試階段

### 4.1 後端測試

```bash
# 測試 API 連線
curl http://localhost:8000/api/health

# 測試路線資料
curl http://localhost:8000/api/route | python3 -m json.tool | head -30

# 測試 Claude API
curl http://localhost:8000/api/test-claude
```

### 4.2 前端目視驗證清單

開啟 `http://localhost:8000` 後確認：

- [ ] 地圖中心在高雄左營/楠梓區
- [ ] 路線往北延伸至橋頭方向（不是往南西子灣）
- [ ] 起點標記在世運主場館（lat≈22.700, lon≈120.295）
- [ ] 8 個補給站標記出現在正確位置
- [ ] Start Race 按鈕在執行 Simulate 前是灰色禁用
- [ ] 所有 runner 在按下 Start Race 後才從起跑線出發
- [ ] Elite（黃色）跑得比 Walker（紫色）快

### 4.3 Agent prompt 一致性驗證

執行 Plan 前確認三個地方的路線描述相同：

| 檔案 | 位置 | 應顯示 |
|------|------|--------|
| `frontend/index.html` | `<textarea id="prompt-input">` | 2026 官方路線（德民路5K→橋新一路10K⋯）|
| `backend/main.py` | `PlanRequest.prompt` | 同上 |
| `backend/agents/planner.py` | `PLANNER_SYSTEM` | 同上 |

---

## 五、部署與維護

### 5.1 啟動伺服器

```bash
cd marathon-sim/backend
python main.py
# 前往 http://localhost:8000
```

### 5.2 常見問題排查

| 症狀 | 原因 | 解法 |
|------|------|------|
| API 金鑰錯誤 | `.env` 未載入 | 確認 `.env` 在 `marathon-sim/` 根目錄 |
| 地圖空白 | 路線資料未載入 | 檢查 `GET /api/route` 回應 |
| Evaluate 按鈕灰色 | Plan 尚未完成 | 等待 Plan SSE 結束 |
| Runner 從奇怪位置出發 | `startDelay` 未清除 | 確認 `progress: 0` |
| 路線往南（西子灣）| 舊 GPX 殘留 | 確認使用 `20260111...gpx` |

---

## 六、技術選型筆記

| 決策 | 選擇 | 原因 |
|------|------|------|
| 地圖 | Leaflet.js | 免費，不需 API 金鑰，輕量 |
| 後端框架 | FastAPI | 原生 async，SSE 支援好 |
| AI SDK | `anthropic.AsyncAnthropic` | 避免阻塞 FastAPI event loop |
| 路線來源 | 官方 GPX | 最高精度，避免所有估算誤差 |
| Runner 顯示 | 150 個代表點 | 瀏覽器效能，代表 10,000 人 |
