# 高雄富邦馬拉松模擬器 — 介面操作手冊

---

## 一、啟動系統

### 前置條件

- Python 3.9+（執行 `python3 --version` 確認）
- Anthropic API 金鑰（已設定在 `.env`）
- 網路連線（載入地圖圖磚需要）

### 啟動步驟

```bash
# 進入後端資料夾
cd marathon-sim/backend

# 安裝套件（第一次執行）
pip install -r ../requirements.txt

# 啟動伺服器
python main.py
```

看到以下訊息代表成功：

```
🏃 Marathon Simulation Server starting on http://localhost:8000
   API docs: http://localhost:8000/docs
   Frontend: http://localhost:8000/
```

開啟瀏覽器前往：**http://localhost:8000**

---

## 二、介面總覽

```
┌─────────────────────────────────────────────────────────────────┐
│  🏃 高雄富邦馬拉松模擬器          [Step 1][Step 2][Step 3]  [狀態]  │  ← 頂部標題列
├────────────────┬─────────────────────────────┬─────────────────┤
│                │                             │                 │
│   左側面板      │         地圖                │   右側面板       │
│   (控制區)      │     (Leaflet.js)            │   (統計區)       │
│                │                             │                 │
│  [← 拖曳縮放]  │                             │  [拖曳縮放 →]   │
└────────────────┴─────────────────────────────┴─────────────────┘
```

### 三個主要區域

| 區域 | 功能 |
|------|------|
| **左側面板** | AI 代理控制、路線 prompt 輸入、比賽控制按鈕 |
| **中央地圖** | 衛星圖 + 路線 + Runner 動畫 |
| **右側面板** | 即時統計、AI 代理對話紀錄、路線資訊 |

---

## 三、操作流程（依序執行）

### Step 1：規劃（Plan）

**位置**：左側面板上方

1. 確認 prompt 輸入框中的路線描述是否正確（預設已填入官方 GPX 路線）
2. 按下 **「🗺️ Plan Marathon」** 按鈕
3. 右側面板的「AI Agent Log」會即時顯示代理的思考過程
4. 看到「✅ Marathon plan complete!」代表完成
5. Step 1 圖示變為綠色 ✓，**Evaluate 按鈕自動啟用**

> 這個步驟呼叫 Claude Opus，通常需要 **20–40 秒**。

**Planner Agent 會決定：**
- 路線摘要（起終點、里程碑）
- 後勤數字（補給站數量、醫護站、流動廁所）
- 安全方案（緊急通道、交管策略）
- 預算估算（新台幣）

---

### Step 2：評估（Evaluate）

**條件**：Step 1 完成後才啟用

1. 按下 **「📋 Evaluate Plan」** 按鈕
2. 右側面板顯示評估進度
3. 完成後右側面板出現評分卡：

```
安全性          ████████░░  82/100
後勤規劃        ███████░░░  75/100
跑者體驗        █████████░  90/100
社區影響        ████████░░  78/100
整體評分        ████████░░  81/100
```

4. 若整體分數 ≥ 70，顯示「✅ Plan Approved」，**Simulate 按鈕啟用**
5. 若分數 < 70，顯示「❌ Plan Rejected」，需重新規劃

> 通常需要 **15–30 秒**。

---

### Step 3：模擬設定（Simulate）

**條件**：Step 2 評估通過後才啟用

1. 按下 **「🏃 Run Simulation」** 按鈕
2. Agent 設定以下參數：
   - 跑者族群分布（Elite / Fast / Average / Recreational / Walker）
   - 配速模型（疲勞衰減、正分差比例）
   - 賽事條件（DNF 率、波次間隔、氣溫）
   - 跑者心聲台詞（繁中 + 英文）
3. 完成後左側面板出現「Simulation Config」摘要
4. **Start Race 按鈕啟用**，地圖上路線已載入

> 通常需要 **10–20 秒**。

---

### Step 4：開始比賽（Start Race）

1. 按下 **「▶ Start Race」** 按鈕
2. **Wave 0（Elite，黃色圓點）**立即從起跑線出發
3. 依序：
   - 約 3 分鐘後：Wave 1（Fast，藍色）
   - 約 6 分鐘後：Wave 2（Average，綠色）
   - 約 9 分鐘後：Wave 3（Recreational，靛色）
   - 約 12 分鐘後：Wave 4（Walker，紫色）
4. 右側上方計時器開始計時
5. 右側「Runner 統計」即時更新

---

## 四、各控制元素說明

### 速度滑桿

```
Simulation speed:
[●─────────] 5x
 1x         20x
```

- **1x**：接近真實馬拉松節奏（適合觀察細節）
- **5x**（預設）：約 1 小時的賽程壓縮至 ~8 分鐘
- **20x**：快速查看整場比賽結果

### ⏸ Pause / ▶ Resume

隨時暫停/恢復動畫。計時器跟著停止。

### ↺ Reset

清除所有狀態，回到初始畫面。Agent Log 會清空，需重新執行 Plan → Evaluate → Simulate。

---

## 五、地圖操作

### 縮放與移動

| 操作 | 功能 |
|------|------|
| 滾輪上/下 | 放大/縮小 |
| 拖曳 | 移動地圖 |
| 右下角 `+` / `-` | 縮放按鈕 |

### 面板縮放（左右側欄）

左右側欄的邊界有**灰色垂直拖曳條**（`⋮`）：

- **拖曳**：調整側欄寬度（最小 0px，最大 560px）
- **雙擊**：收合或展開側欄
- 側欄收合時，地圖自動佔滿剩餘空間

> 建議在「Start Race」後雙擊雙側欄收合，讓地圖全螢幕。

### 地圖圖層

地圖預設顯示 ESRI 衛星圖層。路線以藍色發光線條顯示，起點和終點有標記。

---

## 六、右側面板詳解

### AI Agent Log

即時顯示三個 Agent 的輸出：

| 顏色/標記 | 類型 |
|-----------|------|
| 白色文字 | Agent 的思考過程（thinking）|
| `🔧 Using tool: ...` | Agent 呼叫工具 |
| `✅ ... recorded` | 工具執行成功 |
| `⚙️ Configured: ...` | Simulator 設定完成 |
| 橘色文字 | 錯誤訊息 |

### Race Statistics（比賽統計）

| 欄位 | 說明 |
|------|------|
| Total Runners | 總跑者數（代表 10,000 人）|
| Finished | 已抵達終點人數 |
| Leader Pace | 領跑者目前時速（mph）|
| Leader Mile | 領跑者目前里程 |

### Simulation Config

Step 3 完成後出現，顯示 Agent 設定的模擬參數：

- 跑者總數
- 波次數量
- 正分差比例（second half slowdown）
- DNF 率

---

## 七、跑者圖例

| 顏色 | 類型 | 目標完賽時間 | 特徵 |
|------|------|------------|------|
| 🟡 黃色（有光暈）| Elite | < 3:00 | 最快，Wave 0，最大圓點 |
| 🔵 藍色 | Fast | 3:00–3:45 | Wave 1 |
| 🟢 綠色 | Average | 3:45–4:30 | Wave 2，數量最多 |
| 🔷 靛色 | Recreational | 4:30–6:00 | Wave 3 |
| 🟣 紫色 | Walker | 6:00+ | 最慢，Wave 4，最後出發 |

### 心聲氣泡

比賽中隨機跑者會出現思想泡泡，依路程階段顯示不同台詞：

- **0–30%**（前段）：興奮、體力充沛
- **30–70%**（中段）：開始疲憊、補給站在哪？
- **70–95%**（後段）：撞牆、意志力掙扎
- **95%–終點**：最後衝刺、看到終點線

---

## 八、常見問題

**Q：按下 Plan 後沒有反應？**
後端伺服器未啟動，或 API 金鑰無效。
→ 確認 `http://localhost:8000/api/health` 回傳 `{"api_key_set": true}`

**Q：Evaluate 按鈕是灰色？**
Plan 尚未完成。等待右側 Log 顯示「✅ Marathon plan complete!」。

**Q：Start Race 按鈕是灰色？**
需依序完成：Plan → Evaluate（通過）→ Simulate。三步都完成後才啟用。

**Q：路線沒有出現在地圖上？**
可能是網路問題導致地圖圖磚無法載入，或路線資料讀取失敗。
→ 重新整理頁面，確認伺服器仍在運行。

**Q：所有跑者同時出發，沒有分波？**
Simulate 步驟可能沒完成，使用了預設參數（wave 0 立即出發其餘無延遲）。
→ 確認 Simulator Agent 成功執行並設定 `set_runner_population`。

**Q：想重新規劃，修改 prompt？**
在左側面板的輸入框直接修改文字，然後按 **↺ Reset**，重新從 Plan 開始。

---

## 九、API 端點參考（進階）

| 端點 | 方法 | 說明 |
|------|------|------|
| `/api/health` | GET | 系統狀態 + API 金鑰確認 |
| `/api/route` | GET | 路線座標、補給站、醫護站資料 |
| `/api/plan` | POST | 執行 Planner Agent（SSE 串流）|
| `/api/evaluate` | POST | 執行 Evaluator Agent（SSE 串流）|
| `/api/simulate` | POST | 執行 Simulator Agent（SSE 串流）|
| `/api/sim-params` | GET | 取得模擬參數（供前端動畫使用）|
| `/api/state` | GET | 目前系統狀態（哪些步驟完成）|
| `/api/reset` | POST | 重置所有狀態 |
| `/docs` | GET | FastAPI 自動產生的 API 文件 |
| `/api/test-claude` | GET | 測試 Claude API 連線 |
