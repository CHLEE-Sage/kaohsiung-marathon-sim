# 問題回顧報告：為何問題沒有早被發現？

> 本報告整理本專案開發過程中所有出現的 bug，分析根本原因，並提出下次改進的具體方法。

---

## 一、問題清單

### Bug 1：路線往南走（西子灣方向）而非官方路線

**症狀**：地圖上路線穿越高雄港海面，繞到西子灣，與官方路線圖完全不符。

**根本原因**：
- 開發者（AI）憑印象捏造了高雄地標的 GPS 座標
- 沒有任何驗證步驟確認座標是否落在道路上

**為何沒早發現**：
- 程式可以正常執行，不會報錯
- 路線資料是 Python 陣列，沒有視覺化就無法判斷對錯
- 缺乏「第一步就開地圖看路線」的工作流程

---

### Bug 2：使用了錯誤的 GPX 檔案（21km 南高雄路線）

**症狀**：用了第一份 GPX 後，路線從世運主場館往南到凱旋路折返，而非往北到橋頭。

**根本原因**：
- 第一份 GPX（`高雄富邦馬拉松.gpx`）是 21km 的另一路線（可能是半馬或不同年份）
- 沒有在使用前驗證 GPX 的總距離和路線方向

**為何沒早發現**：
- GPX 本身是合法的 GPS 資料，解析完全正常
- 缺少「總距離是否接近 42km」的自動驗證

---

### Bug 3：國家體育場座標錯誤（誤差約 2km）

**症狀**：起點標記出現在錯誤位置，Nominatim 查詢顯示真實座標 `[22.7028, 120.2936]`，原本 hardcode 是 `[22.6848, 120.2982]`。

**根本原因**：AI 憑記憶估算座標，沒有查詢驗證。

**為何沒早發現**：
- 地圖上差 2km 在 zoom 12 時視覺上不明顯
- 沒有「起點是否在已知地標附近」的斷言

---

### Bug 4：領跑員速度顯示 571.2 mph

**症狀**：Stats 面板顯示領跑員時速 571.2 英里，是飛機速度。

**根本原因**：
```javascript
// 錯誤：假設跑者已跑完全程 26.2 miles
const elitePace = (26.2 / (raceTime / 3600)).toFixed(1);

// 正確：用實際跑完的距離
const elitePace = (leader.progress * 26.2) / (raceTime / 3600);
```

**為何沒早發現**：
- 沒有速度的合理性檢查（馬拉松不可能超過 15 mph）
- 啟動後沒有立即觀察 stats 面板

---

### Bug 5：所有 runner 在 Start Race 前就散佈在地圖上

**症狀**：Simulate 完成後，runner 點已出現在路線各處，而非全部在起跑線。

**根本原因**：
```javascript
const startDelay = Math.random() * 0.05; // 每人預設 0~5% 進度
progress: startDelay  // ← 不是 0
```

**為何沒早發現**：
- 這是「視覺邏輯 bug」，程式不報錯
- 沒有在 Simulate 完成後、Start Race 前截圖檢查起跑位置

---

### Bug 6：Simulator Agent 輸出被忽略

**症狀**：Agent 辛苦產出的速度分布、波次設定完全沒用到，前端用 hardcoded 數字。

**根本原因**：
- 前端 `initRunners()` 有讀取 `simParams`，但直接用 hardcoded 的 `types` 陣列
- Agent 和前端是分開開發的，沒有做「端到端」的整合測試

**為何沒早發現**：
- 視覺上無法分辨「用 Agent 參數」和「用 hardcoded」的差異
- 缺少 console.log 驗證 simParams 是否真的影響行為

---

### Bug 7：Planner prompt 描述舊路線（三個地方不一致）

**症狀**：`frontend/index.html` 的 textarea、`main.py` 的預設值、`planner.py` 的 SYSTEM prompt 描述三個不同路線。

**根本原因**：
- 路線更新了三次（原始估算 → 第一份 GPX → 第二份官方 GPX）
- 每次只更新了部分檔案

**為何沒早發現**：
- 這三個字串分散在三個不同檔案
- 沒有「單一來源」（single source of truth）機制
- 沒有 grep 搜尋確認所有相關地方都更新

---

### Bug 8：工具欄位殘留 Las Vegas 風格

**症狀**：`total_distance_miles`（英里）、`estimated_budget_usd`（美元）、`"e.g., '10:00 PM start'"`（深夜起跑）

**根本原因**：最初從 Las Vegas 馬拉松專案複製過來，沒有系統性地搜尋所有需要更新的欄位。

---

## 二、問題分類

| 分類 | Bug 數量 | 說明 |
|------|---------|------|
| 資料錯誤（路線/座標）| 3 | Bug 1, 2, 3 |
| 計算邏輯錯誤 | 1 | Bug 4 |
| 初始化狀態錯誤 | 2 | Bug 5, 6 |
| 文字/設定不一致 | 2 | Bug 7, 8 |

---

## 三、根本原因分析

### 缺乏「資料驗證層」

所有路線相關的 bug（1、2、3）都可以用一個驗證腳本提前發現：

```python
# 應在開始開發前執行的驗證腳本
def validate_route(coords):
    assert 40 < total_km < 44, f"距離異常: {total_km}km"
    assert 22.68 < coords[0][0] < 22.72, f"起點緯度異常: {coords[0][0]}"
    assert 120.28 < coords[0][1] < 120.31, f"起點經度異常"
    assert max(lats) > 22.75, f"路線未到橋頭（北）: max_lat={max(lats)}"
    assert min(lons) < 120.26, f"路線未到沿海（西）: min_lon={min(lons)}"
    assert haversine(coords[0], coords[-1]) < 1000, f"起終點相距太遠"
    print("✅ 路線驗證通過")
```

### 缺乏「合理性斷言」

Bug 4（571mph）可以用一行解決：

```javascript
// 速度合理性：馬拉松最快約 14 mph，加 buffer 設 20 mph
if (calculatedPace > 20) console.warn('Speed unrealistic:', calculatedPace);
```

### 缺乏「端到端視覺檢查流程」

Bugs 5、6 都是「程式不報錯，但行為錯誤」的類型。需要固定的視覺驗證步驟：

- 啟動後立刻截圖地圖，確認路線方向
- Simulate 完成後，在 Start Race 前確認所有點在起跑線
- Start Race 後 30 秒，確認 Elite 比 Walker 快

### 缺乏「單一來源」架構

Bug 7 是典型的「多處維護同一資訊」問題。正確做法是把路線描述放在一個地方：

```python
# route_data.py 新增
ROUTE_DESCRIPTION_FOR_AGENTS = """
2026 高雄富邦馬拉松官方 GPX 路線：
世運大道 → 左楠路 → 德民路(5K) → 橋都路 → 橋新一路(10K)
→ 成功北路(15K) → 國軒路 → 石路(20K) → 四維路(25K)
→ 沿海路(30K) → 藍昌路(35K) → 軍校路(40K) → FINISH
"""
```

然後 `planner.py`、`simulator.py`、`main.py` 都 import 這個字串，不要各自維護。

---

## 四、下次如何做得更好

### 4.1 開發順序改變

**舊順序（本次問題根源）：**
```
寫程式 → 發現路線錯 → 修路線 → 發現座標錯 → 找 GPX → 發現 GPX 也錯 → 找正確 GPX
```

**建議新順序：**
```
1. 取得官方 GPX 檔案
2. 執行驗證腳本（距離、起終點、方向）
3. 在地圖上預覽 GPX 路線（用 GPX Studio 或 Google Maps import）
4. 確認正確後，才開始寫任何程式
```

### 4.2 加入自動驗證腳本

在 `route_data.py` 底部加入，每次修改後執行：

```python
if __name__ == "__main__":
    print(f"總路徑點: {len(KAOHSIUNG_ROUTE)}")
    lats = [p[0] for p in KAOHSIUNG_ROUTE]
    lons = [p[1] for p in KAOHSIUNG_ROUTE]
    start, end = KAOHSIUNG_ROUTE[0], KAOHSIUNG_ROUTE[-1]

    assert len(KAOHSIUNG_ROUTE) > 50,        "❌ 路徑點太少"
    assert 22.68 < start[0] < 22.72,          "❌ 起點位置異常"
    assert max(lats) > 22.75,                  "❌ 路線未到橋頭"
    assert min(lons) < 120.26,                 "❌ 路線未到沿海"
    assert all(a['index'] < len(KAOHSIUNG_ROUTE) for a in AID_STATIONS), "❌ 補給站 index 超界"
    print("✅ 所有驗證通過")
```

### 4.3 前端加入 Debug 模式

在 URL 加 `?debug=1` 時顯示：

```javascript
const DEBUG = new URLSearchParams(location.search).has('debug');
if (DEBUG) {
  // 顯示所有 runner 的 waveDelaySec
  // 顯示 simParams 是否成功載入
  // 顯示每 10 秒的 leader.progress 和計算出的速度
  // 在地圖上標示每個 waypoint 的 index
}
```

### 4.4 Agent 參數追蹤

讓前端顯示 Agent 參數是否真的被用到：

```javascript
function initRunners() {
  const usingAgentParams = !!(simParams?.set_runner_population);
  console.log(`Runner init: using ${usingAgentParams ? 'AGENT' : 'DEFAULT'} params`);
  if (usingAgentParams) {
    console.table(simParams.set_runner_population);
  }
}
```

### 4.5 建立「更新路線」SOP

每次路線資料更新，必須同步更新以下清單：

```
[ ] backend/route_data.py       ← 座標陣列
[ ] backend/agents/planner.py   ← PLANNER_SYSTEM 路線描述
[ ] backend/agents/simulator.py ← prompt 路線描述
[ ] backend/main.py             ← PlanRequest 預設 prompt
[ ] frontend/index.html         ← textarea 預設文字
[ ] frontend/index.html         ← loadDemoRoute() fallback
[ ] frontend/index.html         ← 路線資訊面板（距離、起終點、起跑時間）
[ ] frontend/index.html         ← 地圖 setView() 中心點
```

---

## 五、總結

本專案遇到的問題幾乎都不是「技術難題」，而是**「缺乏驗證流程」**導致的。

核心教訓：

> **資料 > 程式碼。** 路線資料是基礎，先驗證資料正確，再寫程式。任何 AI 生成或估算的座標，都不如一個真實的 GPX 檔案可靠。

> **視覺 bug 沒有錯誤訊息。** Runner 從錯誤位置出發、速度顯示 571mph、Agent 輸出被忽略——這些程式都能正常執行。必須建立主動的「視覺驗證清單」。

> **多處維護同一資訊是技術債。** 路線描述出現在 5 個地方，任何一次更新都可能漏掉。把共用資訊集中到單一來源（`route_data.py`），其他地方 import。
