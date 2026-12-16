# 2025–2026 AI 跑步教練與運動穿戴市場：競品、缺口與商業模式（與 RunSense 對照）

> 研究日期：2026-12-14。共約 18 次搜尋／擷取；the5krunner 文章全文多次回傳 403，部分內容只能用搜尋摘要。標「（舊）」的是 2023–2024 的資料，現況可能已經改變。

## Q1. 主要產品各自做什麼、多少錢、用什麼 AI 方法？

### Takeaway
市場分成三類：(a) 規則／演算法產生課表的 app（Runna、TrainAsONE、Polar Fitness Program），(b) 硬體廠的訂閱分析層加 LLM 摘要（Garmin Connect+ Active Intelligence、Strava Athlete Intelligence、WHOOP Coach、Oura Advisor、Apple Workout Buddy），(c) 開放資料給第三方 LLM（COROS MCP）。LLM 多半只拿來「解讀數據」，不負責「開課表」。評測對 LLM 解讀的普遍評價是內容空泛、偶有錯誤。

### Cited Findings
**Runna（Strava 旗下）**
- Strava 於 2025 年 4 月宣布收購倫敦的 Runna，未揭露金額；兩個 app 暫時分開營運 — [UKTN](https://www.uktech.news/medtech/strava-acquires-uk-fitness-startup-runna-20250417)、[Strava 支援 FAQ](https://support.strava.com/hc/en-us/articles/35941891603725-Strava-is-Acquiring-Runna)
- Strava 自稱註冊用戶超過 1.5 億 — [Advnture](https://www.advnture.com/tech/apps-software/a-perfect-fit-stravas-150-million-users-get-a-new-running-coach-as-brand-acquires-coaching-app-runna)
- Runna 單買：月費 US$19.99／£15.99，年費 US$119.99／£99.99。Strava+Runna 合購方案只有年繳，US$149.99／£119.99，比分開買約省 US$50（Strava 年費 US$79.99）。Strava 頁面另有 US$139.99 的價格，註明是 4 人方案 — [the5krunner「Is Runna Free?」2026-10](https://the5krunner.com/2026/10/14/is-runna-free/)、[Tom's Guide](https://www.tomsguide.com/wellness/fitness/strava-and-runna-launch-joint-subscription-heres-what-you-need-to-know)、[Runna 說明](https://intercom.help/runna/en/articles/11626438-strava-runna-subscription-guide)
- 2026-06-05 起，新手課表（New to Running、Return to Running、Path to parkrun）改為付費，免費使用只剩試用期 — [the5krunner](https://the5krunner.com/2026/10/14/is-runna-free/)
- 「算不算 AI」有爭議：評論者形容 Runna 是由 app 自動產生並調整課表，行銷上則稱 AI-powered coaching — [the5krunner](https://the5krunner.com/runna/)、[Advnture](https://www.advnture.com/tech/the-highly-anticipated-strava-runna-subscription-lands-giving-runners-ai-powered-coaching-for-less-than-the-price-of-a-pair-of-running-shoes)

**Strava Athlete Intelligence（舊，2024 上線）**
- 2024 年 10 月以 beta 推出，用生成式 AI 對活動資料產生摘要，只開放給訂閱者，只在行動 app；會分析健康與位置資料，洞察只有本人看得到，可以關閉 — [Strava 支援](https://support.strava.com/pl/articles/15401629-athlete-intelligence-w-strava)、[Cycling Weekly](https://www.cyclingweekly.com/news/strava-introduces-artificial-intelligence-feature-for-subscribers)
- 評價兩極：Cycling Weekly 專欄稱它 pointless；論壇有用戶寫「I hate it」；部分奇怪的輸出在網路上被瘋傳（Fortune）；TechRadar 認為「令人印象深刻但非必要」 — [Cycling Weekly](https://cyclingweekly.com/news/strava-says-its-new-ai-feature-is-not-a-novelty-but-i-think-its-pointless)、[Fortune](https://fortune.com/2024/10/11/strava-app-artificial-intelligence-fitness-athletic-memes)、[TechRadar](https://techradar.com/health-fitness/i-used-stravas-new-athlete-intelligence-ai-feature-for-a-week-heres-what-happened)

**Garmin Connect+（Active Intelligence）**
- 2025 年 3 月推出，月費 US$6.99，年費 US$69.99，有 1 個月試用；另有來源寫年費 US$60，數字不一致 — [DC Rainmaker 2025-03](https://dcrainmaker.com/2025/03/garmin-connect-plus-subscription-walkthrough.html)、[TechRadar](https://www.techradar.com/health-fitness/garmin-connect-plus)
- TechRadar 早期實測：AI 洞察「極度空泛、有時錯誤」，Garmin 回應仍在 beta — [TechRadar](https://techradar.com/health-fitness/smartwatches/garmins-new-subscription-ai-feature-is-hilariously-bad-so-far)
- the5krunner 2026-04 的一年回顧，標題是「Still Not Worth It After a Year BUT More To Come」（全文 403，只看到標題） — [the5krunner](https://the5krunner.com/2026/04/20/garmin-connect-plus-review/)
- 用戶反彈集中在「手錶已經很貴還要再訂閱」 — [Android Authority](https://androidauthority.com/everyone-hates-garmins-new-paid-connect-subscription-3544565)、[TechRadar backlash live](https://www.techradar.com/health-fitness/live/live-garmin-connect-backlash-tell-us-what-you-think-about-garmins-new-premium-tier)
- Garmin Coach（免費、內建於手錶）在台灣比較文中被列為免費替代方案 — [CT Yeh 2026-05-26](https://ctyeh.com/articles/5200)

**WHOOP Coach（舊，2023 上線）**
- 以 GPT-4 為基礎，用匿名化會員資料和 WHOOP 自家演算法微調；約 40% 的提問是要建議，最常見的問題是如何改善睡眠 — [OpenAI 客戶案例](https://openai.com/index/whoop)
- 隱私宣稱（來自 WHOOP 或合作方，未經獨立驗證）：資料送進 LLM 前先匿名化，託管方採零保留、不用於訓練 — [Wareable](https://www.wareable.com/wearable-tech/whoop-launches-gpt-4-ai-coach)、[9to5Google](https://9to5google.com/?p=588040)

**COROS EvoLab + MCP（2026）**
- EvoLab 是免費分析層，包含 Load Impact（7 天）和 Base Fitness（6 週），類似 fitness-fatigue 模型 — [COROS](https://coros.com/evolab)
- 2026-05 推出官方 MCP，用唯讀方式把 5 組、共 15 類資料交給「用戶自選的 AI」（ChatGPT、Claude 等） — [the5krunner 2026-05-13](https://the5krunner.com/2026/05/13/coros-mcp-ai-data/)、[GearJunkie](https://gearjunkie.com/technology/coros-partner-chatgpt-claude)
- 「COROS Coaches」從 3 月 16 日開始，可以依 Training Hub 資料詢問強度、恢復、課表建議（年份未明確） — [Android Central](https://www.androidcentral.com/wearables/new-coros-coaching-program)

**Polar Fitness Program**
- 2025-04 推出，每月 €9.99，14 天試用；2025-05 擴展到 iOS 和美國；Polar 稱用 AI 依恢復狀態調整課表；核心 Flow 服務仍免費 — [DC Rainmaker 2025-04](https://dcrainmaker.com/2025/04/polar-launches-premium-subscription-service-says-hold-my-beer.html)、[the5krunner 2025-05](https://the5krunner.com/2025/05/22/polar-expands-subscription-fitness-program/)、[T3](https://www.t3.com/active/fitness-trackers/polar-takes-on-garmin-launches-adaptive-training-subscription)
- Polar Loop（無螢幕手環）不需訂閱，有 Coach 功能，但查不到它是否綁 Fitness Program — [Tom's Guide](https://www.tomsguide.com/wellness/fitness/polar-just-announced-its-own-subscription-plan-following-garmins-connect)

**Apple Workout Buddy（watchOS 26，2025-06 發表）**
- 以 Apple Intelligence 在配對的 iPhone 上處理（不是在手錶上），以語音回饋，必須戴耳機（Apple 擔心喇叭播出健身數據有隱私問題）；先支援英語；iPhone 機型需求各來源說法不一 — [Apple Newsroom](https://www.apple.com/newsroom/2025/06/watchos-26-delivers-more-personalized-ways-to-stay-active-and-connected/)、[DC Rainmaker](https://www.dcrainmaker.com/2025/07/apple-watchos-26-workout-beta-real-world.html)、[Engadget](https://www.engadget.com/wearables/how-to-use-workout-buddy-with-apple-watch-and-ios-26-130000922.html)
- Apple 使用手冊提到 watchOS 27 起支援英語和西班牙語 — [Apple Support](https://support.apple.com/en-ae/guide/watch/apd65c7938e6/watchos)

**Oura Advisor**
- 一開始是實驗性功能，需要用戶同意並設定偏好，之後脫離 beta，對英語用戶開放 — [Wareable（舊，2024）](https://www.wareable.com/health-and-wellbeing/oura-smart-ring-advisor-ai-health-coaching-feature-announcement)

**TrainAsONE / Humango / Kotcha**
- TrainAsONE：App Store 列年費 US$101.99、月費 US$9.99、21 天試用，官網另有免費層；評測稱它「純 AI 深度最強」 — [App Store](https://apps.apple.com/app/id1541355896)、[Runners Picks](https://www.runnerspicks.com/blog/best-ai-running-coaches-2026/)
- Humango：主打跑、騎、游三項的負荷平衡；價格說法不一（約 US$12 到 US$30 一個月，未確認） — [aitoolsbakery](https://aitoolsbakery.com/blog/best-ai-running-coach-apps/)
- Kotcha：與 Eliud Kipchoge 共同創辦，採用他教練團隊的方法；7 天免費試用，之後是 early-bird 月繳或年繳（未列金額） — [App Store](https://apps.apple.com/app/id6746164787)、[Runners Picks](https://www.runnerspicks.com/blog/best-ai-running-coaches-2026/)

### Inferences
- 價格帶大致分三層：硬體廠訂閱約 US$7–11 一個月，獨立 AI 課表 app 約 US$10–20 一個月，教練平台另計。RunSense 若做 B2C，訂價應落在 US$10–15 的區間；更有利的定位是 B2B 教練或團隊工具（見 Q3）。
- 「LLM 只解讀、不決策」是業界主流，也是被批評空泛的原因。RunSense 的 XGBoost 排序器加安全閘門加 ReAct 工具呼叫，正好可以主打「有依據、可驗證的建議」。

### Gaps
- Garmin Connect+ 在 2026 年新增的 AI 功能細節（the5krunner 全文 403）。
- Oura 會員費、Humango 和 Kotcha 的確切價格，本次沒有找到可靠來源。
- Strava Athlete Intelligence 在 2025–2026 是否改版不明。

## Q2. 哪些產品處理了高溫／濕度配速調整、傷痛紅旗分流、不確定性／棄答、資料隱私（本地 vs 雲端 LLM）？

### Takeaway
高溫調整方面，只有 Runna 在 2026-07 推出主動調整配速的「Adapt for Heat」，Garmin 只有被動的熱適應狀態指標。沒有任何產品公開過系統性的傷痛紅旗分流或「不確定時棄答」機制。隱私方面，只有 Apple 主打裝置端處理，其他都是雲端 LLM。這三塊（高溫調整、傷痛分流、不確定時棄答）是 RunSense 最明確的差異化空間。

### Cited Findings
- **Runna Adapt for Heat（2026-07-29）**：依體感溫度（氣溫、濕度、風寒）和訓練時長，在前一天或當天提出建議，門檻大約 20°C（68°F）體感，實際門檻隨跑量變動。用戶從色階天氣預報中選擇預定跑步的時段，再按 Accept 或 Keep as planned。調整內容包括：放慢節奏跑、間歇、計時跑、比賽的配速；把結構化長跑改成對話配速長跑；極端高溫時建議不要在戶外跑。排除坡道課、跑步機，以及新手、傷後、Post-Race 等課表。預報變熱時會在課表卡片上警示。不處理冷、雨、風。安全建議只有「聽身體、補水、太熱就改期」 — [Runna 支援文件](https://support.runna.com/en/articles/18491562-how-does-runna-adapt-my-workouts-for-heat-and-humidity)、[9to5Mac](https://9to5mac.com/2026/07/29/runna-now-automatically-adapts-training-paces-based-on-heat-and-humidity/)、[Engadget](https://engadget.com/2226300/runnas-new-coaching-feature-will-adjust-your-workout-based-on-local-heat-and-humidity)
- Runna 宣稱調整後的課「訓練效益等同涼爽天以正常配速跑」，且不影響課表進度和完賽預測（沒有附上驗證資料） — [Runna 支援文件](https://support.runna.com/en/articles/18491562-how-does-runna-adapt-my-workouts-for-heat-and-humidity)
- 調整後的配速不會自動同步到 Garmin 手錶，用戶要手動重新同步 — [GarminRumors](https://garminrumors.com/runna-rolls-out-adapt-for-heat/)
- **Garmin Heat Acclimation**：0–100% 的狀態指標，在約 22°C 以上，用手機天氣資料加上心率反應計算；只追蹤適應程度，不調整配速目標。有評論者指出，用環境數據估算的結果可能與實際熱負荷不一致（風、遮蔭、配速都會影響） — 來源為搜尋摘要，綜合自 [the5krunner](https://the5krunner.com/2026/07/29/runna-launches-adapt-for-heat-to-adjust-pace-for-weather/) 等
- 人工經驗法則：氣溫（°F）加露點（°F），總和 130–150 時配速放慢 2–3% — [TrainingPeaks blog](https://www.trainingpeaks.com/blog/running-in-the-heat-how-to-adjust-training-and-race-pace/)
- **傷痛與安全**：沒有同儕審查研究證實 Runna 用戶受傷率較高，相關報導只是軼事 — [the5krunner 2026-02](https://the5krunner.com/2026/02/21/runna-ai-marathon-training-injury/)、[TechRadar](https://www.techradar.com/health-fitness/are-ai-training-apps-like-runna-putting-you-at-risk-of-injury-i-asked-a-real-life-running-coach)
- 2026 年 JMIR 系統性回顧計畫書指出，目前還沒有系統性回顧評估 LLM 運動建議的安全性與不良事件 — [JMIR 2026](https://jmir.org/2026/1/e106128)
- 單一受試者的半馬 LLM 教練研究指出，因為沒有對照組，無法做因果歸因 — [arXiv 2509.26593](https://arxiv.org/html/2509.26593v1)
- ChatGPT 實測：它會建議不要帶傷跑，並列出應就醫的症狀，但教練認為它無法找出反覆受傷的根本原因 — [BikeRadar](https://www.bikeradar.com/advice/fitness-and-training/i-asked-chatgpt-to-be-my-new-coach)
- **隱私**：Apple 在 iPhone 端用 Apple Intelligence 處理 — [Engadget](https://www.engadget.com/wearables/how-to-use-workout-buddy-with-apple-watch-and-ios-26-130000922.html)。WHOOP 用雲端 LLM，資料先匿名化，宣稱零保留 — [9to5Google](https://9to5google.com/?p=588040)。COROS MCP 把資料交給用戶自選的第三方 AI，隱私責任轉移到用戶身上 — [the5krunner](https://the5krunner.com/2026/05/13/coros-mcp-ai-data/)。Strava 會分析健康與位置資料 — [Strava 支援](https://support.strava.com/pl/articles/15401629-athlete-intelligence-w-strava)

### Inferences
- Runna 的高溫調整是「只看天氣」的開環調整，不考慮個人熱適應程度和即時心率漂移；Garmin 則只量測、不開處方。RunSense 若能把熱適應狀態、天氣預報和個人歷史結合成閉環配速建議，就填補了兩者之間的缺口。
- 台灣夏季常是高溫高濕（露點高），Runna 只看約 20°C 體感的門檻幾乎天天觸發，也沒有中文介面。在地化的高溫高濕模型是明確賣點。
- 目前沒有競品公開「安全閘門」或「不確定時棄答」，RunSense 可以把這點當作評審亮點，並引用 JMIR 計畫書說明這方面的證據仍是空白。

### Gaps
- Garmin、WHOOP、Oura 是否有傷痛分流或轉介機制，官方文件中沒有找到。
- 找不到任何競品公開的 abstention 或信心度機制，可能只是沒有公開，不代表一定不存在。

## Q3. 教練團隊（B2B）平台與定價；台灣／亞洲對應產品

### Takeaway
B2B 教練平台由 TrainingPeaks（按運動員計價）和 Final Surge（運動員免費、教練年費）主導，兩者都不是 AI 原生，也沒有高溫或安全分流功能。Runna 沒有可確認的俱樂部或教練產品。台灣市場上，主流 AI 教練 app 都沒有中文介面，本地跑步 app 的資料本次幾乎找不到。

### Cited Findings
- TrainingPeaks Coach Edition 月費 US$21.99 起；Unlimited 為 US$54.99 一個月；開通費 US$99（可能已過時）；Basic 方案含 1 名由教練付費的 Premium 運動員和 4 名 Basic 運動員；運動員 Premium 為 US$19.95 一個月或 US$134.99 一年 — [TrainingPeaks for coaches](https://www.trainingpeaks.com/pricing/for-coaches/)、[TrainingPeaks blog](https://www.trainingpeaks.com/blog/trainingpeaks-coach-edition-pricing/)、[TP Help 開通費](https://help.trainingpeaks.com/hc/en-us/articles/204072544)
- Final Surge 不向教練收取每位運動員的費用，運動員免費；Pro Coaching Package 為 100 名運動員 US$390 一年；學校方案 US$24.95 一個月或 US$249.50 一年；超過 100 人需洽詢；另有整合金流的教練生意工具 — [Final Surge pricing](https://finalsurge.com/pricing)、[Final Surge schools](https://finalsurge.com/schools)、[Final Surge coaching business](https://finalsurge.com/coaching-business)
- Runna 是否有俱樂部或教練方案：搜尋沒有結果（無法確認）。
- 台灣比較文（2026-05-26）：Runna 約 US$14.99、Coopah 約 US$13.99、TrainingPeaks Premium 約 US$19.99，三者都「無中文介面」；Garmin Coach 免費 — [CT Yeh](https://ctyeh.com/articles/5200)
- Pacer 在台灣的訂閱價約每月 NT$260 或每年 NT$990，含 AI 教練燃脂計畫 — [App Store（澳門區頁面）](https://apps.apple.com/mo/app/pacer-%E9%81%8B%E5%8B%95%E8%A8%88%E6%AD%A5%E5%99%A8%E5%92%8C%E8%B7%91%E6%AD%A5%E5%81%A5%E8%BA%AB%E6%B8%9B%E8%82%A5%E6%95%99%E7%B7%B4/id600446812)
- TmRun（中國開發商）有 AI 跑步功能，訂閱價為每月 8、每季 15、每年 58（未標幣別） — [App Store](https://apps.apple.com/hk/app/tmrun-%E5%B0%88%E6%A5%AD%E8%B7%91%E6%AD%A5%E6%97%A5%E8%AA%8C%E8%88%87%E8%A8%93%E7%B7%B4%E8%A8%98%E9%8C%84/id6744953505)
- JoiiCoach（台灣虹映科技）：健身教練導引課程，搭配心率裝置制定計畫 — 來源為搜尋摘要（[天下 cw.com.tw](https://www.cw.com.tw/article/5100038)）

### Inferences
- B2B 缺口：現有教練平台是「教練手動排課加數據看板」，沒有 AI 預警（高溫、傷痛紅旗）讓教練快速分流大量學員。RunSense 可以定位為「教練的 AI 副駕：AI 先篩、教練拍板」。可以參考 Final Surge 的定價：運動員免費、教練年費約 US$390／100 人。
- 中文介面加台灣氣候是國際產品的空白區。

### Gaps
- 運動筆記（Running Biji）、iRunner 等台灣 app 的教練功能與定價，本次搜尋沒有找到資料，需要另外查。
- 日本、韓國、中國（如 Keep、咕咚）的 AI 跑步教練本次沒有涵蓋。

## Q4. 2025–2026 市場規模

### Takeaway
研究機構的定義差異很大：純跑步 app 市場在 2025–2026 年約 US$0.7–1.8B；廣義健身 app 市場約 US$12–15B。沒有可靠的「AI 健身教練」獨立市場數字。

### Cited Findings
- 跑步 app：2025 年約 US$0.73B、2026 年約 US$0.84B，2026–2035 年 CAGR 14.2% — [Global Growth Insights](https://www.globalgrowthinsights.com/market-reports/running-apps-market-114237)
- 跑步 app：2025 年 US$1.28B，2033 年 US$3.7B — [GII / SkyQuest](https://www.giiresearch.com/report/sky2026404-running-apps-market-size-share-growth-analysis-by.html)
- 跑者用訓練 app：2026 年 US$1.8B，2035 年 US$5.72B（CAGR 13.7%） — [MarkWide](https://markwideresearch.com/global-workout-apps-for-runners-market)
- SkyQuest 認為個人化 AI 教練和課表是跑步 app 中成長最快的細分市場，但沒有給出金額 — [SkyQuest](https://www.skyquestt.com/report/running-apps-market)
- 健身 app：2025 年 US$12.1B、2026 年 US$13.9B、2033 年 US$33.6B — [Grand View Research](https://grandviewresearch.com/industry-analysis/fitness-app-market)
- 數位健身 app：2026 年 US$15.35B，2031 年 US$28.30B — [Mordor Intelligence](https://www.mordorintelligence.com/industry-reports/digital-fitness-apps-market)
- Fortune Business Insights：2025 年 US$12.27B、2026 年 US$13.94B，但其 CAGR 數字（0.13%）與自己的預測不一致，可信度存疑 — [Fortune Business Insights](https://www.fortunebusinessinsights.com/fitness-app-market-116380)
- eMarketer 認為健康健身產業的未來是「訂閱優先、非硬體主導」 — [eMarketer](https://www.emarketer.com/content/health-fitness-industry-s-future-subscription-first-not-hardware)

### Inferences
- 簡報建議引用 Grand View（健身 app，US$13.9B）和一個跑步專屬數字（約 US$0.8–1.8B），並註明是付費報告的摘要數據、定義不同。
- 產業從硬體轉向訂閱（Garmin、Polar 先後推出訂閱，Strava 和 Runna 合購），證明用戶願意付費，但也累積了「訂閱疲勞」的反彈情緒。

### Gaps
- 台灣或亞洲跑步 app 市場規模、台灣跑者人口數，本次沒有查到。
- 這些市場報告都是付費報告的公開摘要，無法驗證方法論。
