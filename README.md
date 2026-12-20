# RunSense

具安全決策邊界的天候適應型智慧跑步教練系統。

RunSense 回答跑者出門前的一個問題：**今天還能照課表跑嗎？** 它把近 28 天的訓練負荷、當地天氣和身體回報放在一起判斷，給出今天的課表；有風險時直接停跑，不交給 AI 決定。

## 怎麼做決定

| 順序 | 負責 | 做什麼 |
| --- | --- | --- |
| 1 | 固定規則 | 回報胸悶等紅旗症狀，或 WBGT 達 30°C，直接停跑。後面的模型不能推翻。 |
| 2 | 課表排序 | 只在規則放行的候選課表裡排順序。紀錄不足 7 天或信心不夠時不作答，退回保守課表。 |
| 3 | 教練 | AI 健康教練只能查資料和提建議。教練按下確認，課表才會變。 |

主要功能：

- **今日訓練**：課表、ACWR 負荷比、WBGT，以及早、中、晚各時段的換算配速
- **AI 健康教練**：附文獻出處的問答、衛教圖卡、替代課表提案，可用本機 Ollama 執行
- **教練端**：團隊總覽、課表排程、聊天室排課與確認
- **隱私授權**：選手分四項決定教練能看什麼，由 PostgreSQL Row-Level Security 強制執行
- **Garmin 匯入**：活動、FIT 紀錄、睡眠與靜止心率

## 專案結構

| 目錄 | 內容 | 技術 |
| --- | --- | --- |
| `backend/` | REST API、規則、負荷計算、課表排序、AI 教練 | FastAPI、PostgreSQL 16、SQLAlchemy、Alembic、XGBoost |
| `backend/ml/` | 離線訓練與評估 | XGBoost |
| `web/` | 選手與教練網頁，**主要前端** | React 19、TypeScript、Vite |
| `mobile/` | 行動 App，展示用 | Expo、React Native |
| `client/` | 手動訓練紀錄的離線儲存與同步 | TypeScript、SQLite |
| `CONTEXT.md` | 領域詞彙表，改程式前先看 | |

## 第一次安裝（Windows）

先裝好：

- Python 3.11 以上（要有 `py` 指令）
- Node.js 22 以上
- Docker Desktop，並且已經開啟
- 選用：[Ollama](https://ollama.com)，AI 教練要在本機執行時才需要

```powershell
git clone https://github.com/Alan52254/runsense.git
cd runsense
Copy-Item backend\.env.example backend\.env
powershell -ExecutionPolicy Bypass -File .\start-runsense.ps1
```

`start-runsense.ps1` 會建立 Python 環境、安裝依賴、啟動資料庫、建立資料表、灌入示範帳號、建置前端，最後打開 <http://localhost:5173>。

要用本機 AI 教練，再下載模型（約 4.7 GB）：

```powershell
ollama pull qwen2.5:7b
```

## 之後每次啟動

```powershell
.\dev.ps1
```

前後端跑在同一個視窗，關掉視窗就會全部停止。API 文件在 <http://127.0.0.1:8000/docs>。

`dev.ps1` 不會安裝套件、更新資料表或灌資料。拉到新的 migration 或依賴時，重跑一次 `start-runsense.ps1`。

### macOS / Linux

```bash
cd backend
docker compose up -d --wait
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
python scripts/seed_demo_personas.py
uvicorn app.main:app --port 8000
```

另開一個終端機：

```bash
cd web
npm install
VITE_API_BASE_URL=/api npm run dev
```

### 只看畫面，不開後端

```bash
cd web && npm install && npm run demo:offline
```

網址是 <http://localhost:5174>，使用內建的示範資料。

## 示範帳號

只有 `COMPETITION_DEMO_ONLY=true` 時能登入，帳號和資料都是虛構的。登入頁有快速帳號卡片。

| 情境 | Email | 密碼 |
| --- | --- | --- |
| 臺北，教練 | `runner.taipei@runsense.demo` | `TaipeiDemo!2026` |
| 東京，一般選手 | `runner.tokyo@runsense.demo` | `TokyoDemo!2026` |
| 倫敦，傷後選手 | `runner.london@runsense.demo` | `LondonDemo!2026` |
| 臺北，濕熱黑旗 | `runner.heat@runsense.demo` | `HeatDemo!2026` |
| 臺中，胸悶停跑 | `runner.triage@runsense.demo` | `TriageDemo!2026` |

教練模式的示範驗證碼是 `424242`。

濕熱和胸悶兩個情境由重設腳本建立。展示當天先執行一次；它會清掉示範團隊的聊天、提案和排課：

```powershell
cd backend
$env:DATABASE_URL = 'postgresql+psycopg://postgres:postgres@localhost:5432/runsense'
$env:COMPETITION_DEMO_ONLY = 'true'
.venv\Scripts\python.exe scripts\demo_reset.py --apply
```

天氣快取 10 分鐘後會更新成真實天氣，濕熱情境要在重設後 10 分鐘內展示。

## 環境變數

設定寫在 `backend/.env`，完整清單見 [`backend/.env.example`](backend/.env.example)。沒有任何金鑰也能啟動。

| 變數 | 用途 |
| --- | --- |
| `RUNSENSE_PRIVACY_MODE` | `local`：健康教練只用本機 Ollama。**沒設定時等於 `cloud`。** |
| `RUNSENSE_TEAM_CHAT_CLOUD` | `local` 模式下，設為 `true` 可讓聊天室的 @AI 使用 Groq。聊天內容會送到雲端；健康教練仍留在本機。 |
| `OLLAMA_COACH_MODEL` | 本機教練模型，預設 `qwen2.5:7b` |
| `GROQ_API_KEY`、`GEMINI_API_KEY` | 雲端模型，選用 |
| `CWA_API_KEY`、`OPENWEATHER_API_KEY` | 天氣來源，選用 |
| `PLAN_RANKER_MODE` | `ml`：由校準後的 XGBoost 排序，**沒設定時的預設值**；`shadow_ml`：規則負責正式排序，模型只在旁評分，`.env.example` 填的是這個；`deterministic`：只用規則 |
| `DEMO_JWT_SECRET` | 登入權杖密鑰，自己換一段長的隨機字串 |

目前使用的模型和隱私模式可以在 <http://127.0.0.1:8000/healthz/providers> 查看。

## 測試

```powershell
cd backend; .venv\Scripts\python.exe -m pytest
```

```powershell
cd web; npm test; npm run build
```

需要資料庫的後端測試在沒有設定 `TEST_DATABASE_URL` 時會跳過。測試會清空資料表，所以這個資料庫必須和開發用的分開，設定方式見 [`backend/README.md`](backend/README.md)。

剛 clone 時 `test_claims_manifest.py` 會失敗，因為它比對的 `docs/competition/claims.json` 不在 repo 裡。先產生一次即可（`web/`、`client/`、`mobile/` 要先各自 `npm install`）：

```powershell
cd backend; .venv\Scripts\python.exe scripts\claims_manifest.py
```

## 模型評估

訓練好的模型在 `backend/app/ml_models/`，clone 後可以直接使用，不需要重新訓練。

以一位跑者 588 天的紀錄做時間序回測：

| 模型 | 整體 MRR | 願意作答的比例 |
| --- | --- | --- |
| 固定規則 | 0.417 | 100% |
| 邏輯迴歸 | 0.633 | 49% |
| XGBoost（校準後） | 0.631 | 79% |

兩個模型的整體分數差不多，差別在 XGBoost 願意作答的日子比較多。標準答案是跑者當天實際跑的課表，所以分數代表吻合程度，不代表課表最適合。真實資料只有一位跑者，不能推論到所有人。

## 不在 repo 裡的檔案

這個 repo 是公開的，以下檔案已列入 `.gitignore`，要另外備份：

| 路徑 | 內容 |
| --- | --- |
| `dataset/` | 真實跑者的 Garmin 匯出檔，含個人健康資料。只有重新訓練模型時需要 |
| `docs/` | 設計決策紀錄、研究筆記、競賽文件 |
| `deliverables/`、`.scratch/` | 講稿、工作筆記 |
| `backend/.env`、`web/.env` | 金鑰與本機設定 |

資料庫內容存在 Docker volume `runsense_pgdata`，刪除專案資料夾不會影響它。

## 常見問題

| 狀況 | 處理 |
| --- | --- |
| `Port 8000 is already in use` | 已經有一組在執行。關掉舊視窗，不要開兩組 |
| `Docker did not start` | 手動開啟 Docker Desktop，等它就緒再執行一次 |
| 顯示「教練目前連線不上」 | 後端剛重啟或已停止。看 `dev.ps1` 視窗是否還在，再按「重新傳送」 |
| 重新整理後回到登入頁 | 這是設計行為，為了保護隱私 |
| 登入被拒 | 確認 `COMPETITION_DEMO_ONLY=true`，而且灌過示範帳號 |
| 選手頁顯示內建示範資料 | 這個帳號沒有近期紀錄，執行上面的重設腳本 |

## 更多文件

- [`backend/README.md`](backend/README.md)：API、資料表權限、測試設定
- [`backend/ml/README.md`](backend/ml/README.md)：離線訓練流程
- [`web/README.md`](web/README.md)：前端資料模式與各畫面的資料來源

RunSense 提供訓練參考，不是醫療器材，也不能取代醫師診斷。
