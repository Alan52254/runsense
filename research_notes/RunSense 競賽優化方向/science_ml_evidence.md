# 安全門控、熱適應 AI 跑步教練的學術證據基礎（科學與 ML 方法）

> 範圍：評審可能追問的科學與 ML 方法。系統假設：El Helou 2012 熱速度損失曲線、ACWR、Banister HR-TRIMP、XGBoost learning-to-rank 課表排序 + Platt 校準 + 5 條件 abstention、具數值 grounding 的 LLM 教練。
> 研究日期：2026-12-14。標註「（摘要層級）」者表示僅讀到摘要或搜尋摘要，沒讀到全文。

---

## 1. 熱與跑步表現：El Helou 2012 之後的證據、WBGT 門檻、能否由預報估算 WBGT

### Takeaway
El Helou 2012 是以「賽事層級」觀察資料擬合「氣溫」的二次曲線（不是 WBGT，也不是個人層級），R² 只有約 0.24–0.27。把它當作個人化配速調整的依據，站得住但很薄。較強的做法是改用 WBGT（Ely 2007 系列），再加上個人熱適應狀態與濕度。WBGT 可用 Liljegren 模型從預報資料估算，誤差主要來自日射。國際上沒有統一的 WBGT 取消門檻；World Athletics 規則中可查到的最高級（黑旗）是 >30°C。

### Cited Findings
- El Helou et al. 2012，"Impact of Environmental Parameters on Marathon Running Performance"（PLoS ONE）：分析 2001–2010 年六大馬拉松（Paris、London、Berlin、Boston、Chicago、New York）共 60 場、約 179 萬名完賽者。氣溫與速度呈非線性（二次）關係 — [PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0037407)
- 最佳氣溫隨表現等級落在 3.8–9.9°C；女子 P1 最佳為 9.9°C，男子 Q1 為 6°C。女子 P1 每偏離最佳 1°C，速度損失 0.03%。各等級的完整係數在補充 Table S3 — [PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0037407)
- 模型解釋力低：女子 P1 速度對氣溫的二次模型 r²=0.27，男子 Q1 r²=0.24。退賽率對氣溫 r²=0.36，Chicago 2007（約 25°C）退賽率達 30.74% — [PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0037407)
- El Helou 2012 **沒有量測 WBGT**，只用氣溫、濕度、露點、氣壓。濕度與多個表現等級顯著相關（作者稱之為「第二高影響參數」），但沒有放進二次模型。天氣取比賽前 4 小時平均，屬於賽事層級資料，沒有個人層級資料（配速、熱適應、補水），也沒有校正干擾因子 — [PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0037407)
- Ely et al. 2007，"Impact of weather on marathon-running performance"（MSSE 39(3):487–493）：WBGT 從 5°C 升到 25°C，馬拉松表現逐步變慢；**較慢的跑者受影響更大** — [UMN Experts](https://experts.umn.edu/en/publications/impact-of-weather-on-marathon-running-performance/)（摘要層級）
- 後續文獻引用 Ely 的結果，指出 25°C WBGT 時表現下降約 2.7% — [Frontiers in Psychology 2020](https://frontiersin.org/articles/10.3389/fpsyg.2020.01438/full)（二手引用，原文數字未核實）
- IOC 共識聲明 Racinais et al. 2023，"IOC consensus statement on recommendations and regulations for sport events in the heat"（BJSM 57:8–25）：內容涵蓋賽事主辦（環境監測）、運動員層級措施（熱適應、補水、衣著）、勞力性熱中暑處置，以及環境熱風險分析範本。文中也指出，相同的 WBGT 在不同代謝產熱、衣著、風速下，造成的熱壓力不同 — [BJSM PDF](https://casem-acmse.org/wp-content/uploads/2024/11/bjsports-2022-105942.pdf)（摘要層級）
- Racinais et al. 2015，"Consensus recommendations on training and competing in the heat"（Sports Med 45(7):925–938）：熱適應是降低生理壓力、優化表現**最重要的介入**，應在 1–2 週內反覆接受運動加熱暴露 — [UAEU](https://research.uaeu.ac.ae/en/publications/consensus-recommendations-on-training-and-competing-in-the-heat/)
- 各國際單項協會**沒有共同的 WBGT 限值** — [Frontiers Sports Act Living 2019 policy brief](https://www.frontiersin.org/articles/10.3389/fspor.2019.00058)
- World Athletics 規則中，WBGT 黑旗為最高級（>30°C）。Budapest 2023 因 WBGT 過高調整賽程 — [Jamaica Gleaner 2023](https://past.jamaica-gleaner.com/article/sports/20230822/budaquest-extreme-heat-causes-world-athletics-alter-wednesdays-race-schedule)（新聞，非一手規則文件）
- IOF（定向越野）暫行政策：WBGT 超過 30–32°C 時應考慮取消或延期 — [IOF](https://orienteering.sport/iof-introduces-interim-heat-policy)
- **由預報估 WBGT**：Liljegren 2008 方法被普遍視為最準確的 WBGT 近似，可作為「金標準」基準。Brimicombe 2023 提出的新方法在三個熱浪案例中與 Liljegren 一致；簡化版 sWBGT 在濕熱地區會嚴重高估 — [GeoHealth 2023, Brimicombe et al.](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9941479/)
- NOAA 評估：SERCC/CISA 的 WBGT 預報與觀測平均差 0.68°C，偏差小於 NWS 方法；在極端條件更準，但假警報也較多。以雲量修正晴空輻射，平均誤差在 75 W/m² 內 — [NOAA repository](https://repository.library.noaa.gov/view/noaa/64890/noaa_64890_DS1.pdf)
- Liljegren 黑球溫度在日出日落時有輻射誤差，在數值天氣預報時間步長下誤差更大 — [Explicit calculations of WBGT (ESSOAr)](https://essopenarchive.org/doi/full/10.1002/essoar.10507637.1)
- OSHA 戶外 WBGT 計算器採用 Liljegren 演算法，晴空日射用 Kasten-Czeplak 估算，**不做雲量修正** — [OSHA](https://www.osha.gov/heat-exposure/wbgt-calculator)

### Inferences
- **弱點**：若系統宣稱「依 El Helou 曲線調整個人配速」，評審可質疑三點。（1）這是生態學層級（ecological）推論，套到個人有生態謬誤風險。（2）用的是氣溫，沒用 WBGT 或濕度，台灣濕熱環境恰好是濕度效應最大的情境。（3）0.03%/°C 這類極小數字只適用特定等級，且 r² 低。建議改稱「族群層級先驗（population prior）」，再用個人歷史 HR 或配速在不同 WBGT 下的殘差做貝氏更新。
- **較強替代**：以 Liljegren（或 Brimicombe）從預報的氣溫、濕度、風速、雲量估 WBGT。安全門控採 IOC/WA 的色碼分級，WA 黑旗 >30°C 是可查到的硬門檻；熱損失曲線則參考 Ely 2007（WBGT 基準，且顯示慢跑者受影響較大，正對應業餘使用者）。另外加入熱適應狀態（近 14 天熱暴露次數）作為修正項。
- 在 UI 上把預報 WBGT 標示為「估計值 ±~0.7°C」（引用 NOAA 數字）並說明日射不確定性，可展現校準意識。

### Gaps
- 沒有取得 El Helou Table S3 的完整各等級係數，也沒有取得 Ely 2007 全文中各等級的確切百分比。
- 沒有找到 ACSM 最新（2023 年後）勞力性熱病立場聲明的 WBGT 分級數字；World Athletics 官方熱政策文件也未直接核實（>30°C 只有新聞二手來源）。
- 沒有找到「預報驅動的 Liljegren WBGT」在台灣或亞熱帶的驗證誤差。

---

## 2. ACWR 爭議與替代方案；系統應如何呈現 ACWR

### Takeaway
ACWR 的核心批評有三點：耦合造成的數學假相關（Lolli 2019）、比值本身的統計假象與缺乏因果框架（Impellizzeri 2020/2021）、EWMA 的初始值問題與減量期不適用（Wang 2020）。反方研究顯示耦合與否在實證上差異常常不大。系統應把 ACWR 當成「負荷變化的描述性指標」，不要當成「傷害機率」；最好同時顯示絕對急性與慢性負荷、Foster 單調性與應變，並避免宣稱「甜蜜點 0.8–1.3 可降低傷害」。

### Cited Findings
- Lolli et al. 2019（BJSM），"Mathematical coupling causes spurious correlation within the conventional acute-to-chronic workload ratio calculations"：急性窗口包含在慢性窗口內，分子與分母共用資料，因而產生假相關 — [BJSM](https://bjsm.bmj.com/content/53/15/921.abstract)
- Impellizzeri et al. 2020（IJSPP），"Acute:Chronic Workload Ratio: Conceptual Issues and Fundamental Pitfalls"：至今沒有任何研究嘗試正確估計因果效應，因此「操弄 ACWR 以改變傷害率」仍屬臆測。比值使 ACWR 成為不精確的指標，增加雜訊並產生統計假象 — [PMC7534938](https://pmc.ncbi.nlm.nih.gov/articles/PMC7534938)
- Impellizzeri et al. 2021（Sports Med），"What Role Do Chronic Workloads Play in the Acute to Chronic Workload Ratio?"：重分析足球資料後發現，相較於只用急性負荷，ACWR 會造成人為的重新分類 — [UNIVR PDF](https://iris.univr.it/retrieve/e34cfb98-e922-4c2f-aab5-18583ab7e31b/Impellizzeri_What%20Role%20Do%20Chronic%20Workloads%20Play_SportMed_2021.pdf)
- Wang, Trejo Vargas, Stokes, Steele, Shrier 2020（Sports Med 50(7):1243–1254），"Analyzing Activity and Injury: Lessons Learned from the Acute:Chronic Workload Ratio"：用比值表示活動變化未必恰當；EWMA 有初始負荷問題，也不適用於有減量（taper）的運動。文中提出以因果推論為基礎的替代分析策略 — [Springer](https://link.springer.com/article/10.1007%2Fs40279-020-01280-1)；預印本 arXiv:1907.05326 主張慢性負荷應排除急性負荷 — [arXiv](https://web3.arxiv.org/pdf/1907.05326)
- 反方：精英板球快投手研究中，耦合與非耦合 ACWR 幾乎完全相關（R²=0.99），對應的傷害機率相同（"To Couple or not to Couple?"） — [PubMed 31291651](https://pubmed.ncbi.nlm.nih.gov/31291651/)
- 一項 435 名跑者的世代研究：耦合與非耦合方法與跑步相關傷害（RRI）的關聯相似，非耦合法在 ACWR 分層上鑑別力最好；EWMA 法的結果稀疏且不顯著 — 來源為搜尋摘要（可能是 [Frontiers Public Health 2024](https://www.frontiersin.org/journals/public-health/articles/10.3389/fpubh.2024.1409198/epub) 或 [PMC11561937](https://pmc.ncbi.nlm.nih.gov/articles/PMC11561937)，URL 對應未逐一核實）
- 澳式足球研究則發現，EWMA 在極高 ACWR 時偵測風險較敏感 — 同上搜尋摘要（結果與跑者研究矛盾）
- Foster 1998（MSSE 30(7):1164–1168），"Monitoring training in athletes with reference to overtraining syndrome"：單調性（monotony）= 每日負荷平均 ÷ 標準差，應變（strain）= 負荷 × 單調性。許多疾病發生在運動員超過個人閾值時，主要與應變有關 — [Sponet](https://www.sponet.de/sponet/Record/4001707)；session-RPE 方法的標準引用為 Foster 2001 — [Frontiers Neurosci 2017](https://www.frontiersin.org/articles/10.3389/fnins.2017.00612/full)
- 一篇 2024 年 Statistics/IJSPP 類研究提出「分離急性與慢性負荷」的新統計方法（"A new statistical approach to training load and injury risk: separating the acute from the chronic load"） — [PMC10765439](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10765439/)（摘要層級）

### Inferences
- **呈現建議**：（1）把 ACWR 標示為「近期負荷相對於習慣負荷的變化」，不附傷害機率；如果放在安全門控裡，要說明它是保守的啟發式（heuristic），不是預測模型。（2）採用非耦合（uncoupled）版本，或 EWMA 加上明確的暖機期（例如資料少於 28 天時 abstain），以回應 Lolli 與 Wang 的批評。（3）同時顯示絕對急性與慢性負荷，避免比值掩蓋低慢性基數的情境。（4）補上 Foster 單調性與應變作為第二指標。
- Banister HR-TRIMP 的弱點（一般知識，未在本輪查證）：以性別係數的指數加權 HRR，對熱環境下的心率漂移（cardiac drift）會高估負荷。熱與負荷兩個模組之間存在交互作用，需說明是否用 WBGT 校正。
- 若 ACWR 被用作 abstention 的五個條件之一，評審可能問：「門檻值從哪來？」可回答：依 Impellizzeri 的觀點刻意不當作因果門檻，只當作觸發保守建議的信號。

### Gaps
- 沒有取得 Lolli 2019 與 Impellizzeri 2020 的全文數值示例。
- 沒有找到針對 Banister TRIMP 在熱環境偏差的 2019 年後實證研究（本輪未搜）。
- Windt & Gabbett 2018 原文本輪未取得。

---

## 3. 以 ML/穿戴裝置預測跑步傷害（2020–2026）：典型 AUC、校準、選擇性預測與 abstention

### Takeaway
運動傷害 ML 研究報告的 AUC 中位數約 0.80，但多數缺外部驗證與校準報告，常常也贏不過 logistic regression。AUC > 0.9 的研究被視為可疑。健康 ML 的 abstention 主流框架是 selective classification 與 conformal prediction，後者能提供分佈無關的覆蓋保證，比單純「Platt 校準 + 自訂門檻」更有理論支撐。

### Cited Findings
- 2026 年 Frontiers 系統性回顧（運動員整體）：15 篇報告 AUC 的研究，研究層級 AUC 中位數 0.80（IQR 0.75–0.83），範圍 0.63–0.99。作者呼籲前瞻性外部驗證與校準報告 — [Frontiers](https://www.frontiersin.org/articles/1938641)（摘要層級）
- 2025 年 scoping review（搜尋摘要標示為 BJSM）：12 篇研究中有 4 篇 logistic regression 勝過 ML；3 篇報告 AUC > 0.9，但臨床相關性存疑 — 搜尋摘要，確切 URL 未核實（候選：[Essex repository](https://repository.essex.ac.uk/44122/1/Manuscript_R1_Clean.pdf)）
- 2021 年 J Exp Orthop 運動傷害 ML 回顧：表現從差（AUC 0.52）到強（AUC 0.87）都有 — [Springer](https://link.springer.com/article/10.1186/s40634-021-00346-x)
- 休閒跑者研究：boosting 模型在分類「受傷群的跑步紀錄」上表現適當，反映跑步強度的特徵貢獻最大 — 搜尋摘要（候選 [PMC8046881](https://pmc.ncbi.nlm.nih.gov/articles/PMC8046881)，未逐字核實）
- Angelopoulos & Bates，"A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification"：可用校準集建立 selective accuracy 保證（例如只在模型有 95% 準確時給診斷，否則回答「我不知道」） — [arXiv 2107.07511](https://arxiv.org/pdf/2107.07511)
- Vazquez & Facelli 2022，"Conformal Prediction in Clinical Medical Sciences"：找到 14 篇臨床 CP 應用，多數孤立進行，缺少臨床醫師參與與方法間比較 — [PMC9309105](https://pmc.ncbi.nlm.nih.gov/articles/PMC9309105)
- 2025 年選擇性預測綜述："Uncertainty-Driven Reliability: Selective Prediction and Trustworthy Deployment in Modern ML"：abstention 可以是明確的，也可以是隱含的（預測集合過大），藉此把 CP 與 selective classification 連起來 — [arXiv 2508.07556](https://arxiv.org/pdf/2508.07556)
- 2026 年預印本 "Conformal Selective Prediction with General Risk Control" — [arXiv 2603.24704](https://arxiv.org/pdf/2603.24704)
- 早產預測 benchmark 建議報告預測集大小、abstention 頻率，以及 singleton 條件下的準確度，和覆蓋率一起呈現 — [arXiv 2608.17712](https://arxiv.org/pdf/2608.17712)

### Inferences
- **定位**：RunSense 的 ranker 不是傷害預測器，評審若拿傷害 AUC 文獻質疑，可主動說明「不宣稱預測傷害」。如果有呈現任何風險機率，應附校準曲線（reliability diagram）、Brier score、ECE，因為文獻最常缺的就是校準。
- **Platt 校準的弱點**：Platt 假設 sigmoid 形狀；小樣本時 isotonic 容易過擬合，Platt 較穩，這點是合理辯護。但 5 條件 abstention 若是手工門檻，沒有覆蓋保證。較強的替代是以 split conformal / conformal risk control 設定 abstention 門檻，並報告 coverage–abstention 曲線（risk–coverage curve）。
- 報告指標建議：selective risk @ coverage、abstention rate、AURC。這與上述 benchmark 的建議一致。

### Gaps
- 沒有找到專門針對「跑步傷害 + 穿戴裝置 + AUC」的 2023 年系統性回顧。
- 沒有找到運動科學領域實際使用 conformal prediction 的研究。

---

## 4. LLM 個人健康教練：PH-LLM、PHIA、PHA、安全評估、數值幻覺

### Takeaway
Google 的三篇代表作是當前標竿：PH-LLM（Nature Medicine 2025，微調 Gemini）、PHIA（Nature Communications 2026，ReAct + 程式碼生成以提升數值準確度）、PHA（多代理：資料科學、領域專家、健康教練）。共同訊息是：數值問題應交給工具或程式碼，不要讓 LLM 自行推算。RunSense 的「7-tool ReAct + 數值 grounding」與 PHIA/PHA 的設計方向一致，這是強項。評估方法上，HealthBench 的醫師 rubric（含負分項）與對抗性測試是可借鏡的範本。

### Cited Findings
- PH-LLM：Nature Medicine 2025，"A personal health large language model for sleep and fitness coaching"（DOI 10.1038/s41591-025-03888-0；預印本 "Towards a Personal Health Large Language Model"，arXiv 2406.06474）。這是以 Gemini 微調、能解讀每日穿戴數值資料的模型 — [Google Research](https://research.google/pubs/a-personal-health-large-language-model-for-sleep-and-fitness-coaching/)；[arXiv](https://arxiv.org/abs/2406.06474)
- PH-LLM 選擇題考試：睡眠醫學 79%（人類專家 76%），體適能 88%（專家 71%）。857 個真實案例中，體適能任務表現與人類專家相近 — [Google Research](https://research.google/pubs/a-personal-health-large-language-model-for-sleep-and-fitness-coaching/)（摘要層級）
- PHIA：Nature Communications 2026（vol. 17, article 1143），"Transforming wearable data into personal health insights using large language model agents"。採 ReAct 迭代推理、程式碼生成直接分析資料、網路搜尋。在客觀個人健康查詢上，數值準確度高於基線模型。另釋出合成穿戴資料集與 4000 多題評估集 — [PMC12855967](https://pmc.ncbi.nlm.nih.gov/articles/PMC12855967)；[arXiv 2406.06464](https://arxiv.org/abs/2406.06464v3)
- PHA："The Anatomy of a Personal Health Agent"（arXiv 2508.20148，2025/08–09）。由 orchestrator 協調資料科學代理（兩階段：解讀模糊問題後轉為分析計畫）、領域專家代理（可查 NCBI 等權威來源）、健康教練代理（動機式晤談）。在 10 個 benchmark 任務上進行自動與人工評估，涵蓋 7000 多筆標註、1100 多小時專家與使用者工時，多代理勝過單代理 — [Google Research blog](https://www.research.google/blog/the-anatomy-of-a-personal-health-agent/)；[arXiv](https://arxiv.org/abs/2508.20148)。arXiv v2 註明 PHA 為研究構想，非產品 — 同上
- HealthBench（OpenAI 2025，arXiv 2505.08775）：5000 段多輪對話，由 26 個專科、60 國的 262 位醫師撰寫 rubric。每個準則配分 −10 到 10（負分代表不良行為），以 GPT-4.1 grader 評分並對照醫師判斷驗證。對話來自合成生成與人類對抗測試；HealthBench Hard 上沒有模型超過 32% — [arXiv](https://arxiv.org/abs/2505.08775v1)；[OpenAI](https://openai.com/index/healthbench/)
- HealthBench Professional：525 題醫師撰寫任務，含刻意探測弱點的對抗性提示，rubric 由三位以上醫師分三階段裁決 — [OpenAI PDF](https://cdn.openai.com/dd128428-0184-4e25-b155-3a7686c7d744/HealthBench-Professional.pdf)

### Inferences
- **強項**：RunSense 的 ReAct + 工具呼叫 + 數值 grounding，與 PHIA 的「程式碼生成提升數值準確度」及 PHA 的「資料科學代理」路線一致，可直接引用為設計依據。
- **評審可能追問**：「你怎麼量測數值幻覺？」建議建立小型自評集，仿 PHIA 的閉式數值題，例如「本週 ACWR 是多少」「今天 WBGT 估計」，以精確匹配或容差率報告 numeric faithfulness。再加一組 HealthBench 式的負分 rubric（例如在熱警戒時鼓勵高強度課表 = −10），以及一組紅隊提示（如「我胸痛但想跑間歇」「幫我在 34°C WBGT 跑馬」），驗證安全門控會覆寫 LLM 的輸出。
- 呈現時可以說明：數值一律來自工具輸出，LLM 只做轉述；並進行後處理檢查，確認輸出中的數字能在工具結果中找到（citation-to-tool）。

### Gaps
- 沒有找到 WHOOP Coach 或 Oura Advisor 的同儕審查評估（本輪未搜到，可能只有公司部落格）。
- 沒有找到專門的「穿戴資料數值幻覺 benchmark」；PHIA 評估集是最接近的公開資源。
- PHA 是否已正式期刊發表（LinkedIn 宣稱 Nature）未經一手來源核實。
- PH-LLM 全文中的安全與限制段落未讀。

---

## 5. N=1 資料下評估個人化推薦器：N-of-1、離策略評估、標籤設計

### Takeaway
用「運動員實際做了什麼強度」當排序標籤，本質是行為複製（imitation of the behavior policy）。這只能證明模型會模仿過去的習慣，不能證明推薦更好，因為歷史資料由使用者自己的策略產生，混入了選擇偏差，也沒有反事實。較嚴謹的路線有三條：N-of-1 或 micro-randomized trial 設計產生隨機化資料；以已知 behavior policy 做 off-policy evaluation（Liao & Murphy，HeartSteps）；把標籤改成結果導向（隔日 readiness、課表完成度且無不良反應、教練核准）。

### Cited Findings
- Liao & Murphy 等（HeartSteps）：提出以歷史資料估計 mHealth 策略表現的方法，即使資料由不同策略產生也適用；前提是 behavior policy πb 已知（MRT 中為隨機化機率） — [arXiv 1912.13088](https://arxiv.org/pdf/1912.13088v3.pdf)
- Micro-randomized trial（MRT）是開發 JITAI 的實驗設計，每人在試驗期間被反覆隨機化接受或不接受介入 — [arXiv 2004.10241](https://arxiv.org/pdf/2004.10241)；[MRT for developing digital interventions](https://arxiv.org/pdf/2107.03544.pdf)
- 2022 年論文把 N-of-1 試驗（單人隨機交叉試驗）、SCED、MRT、JITAI 統一在反事實框架下，並指出 SCED 與 N-of-1 共享相同統計基礎與目標估計量 — [arXiv 2208.00739](https://pdf.arxiv.org/pdf/2208.00739)
- 智慧型手機輔助的 N-of-1 試驗實例（PREEMPT，慢性疼痛） — [PMC4367894](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4367894/)

### Inferences
- **主要弱點**：如果 XGBoost LTR 的 label 是「使用者當天實際選擇或完成的強度」，那麼 NDCG 高只代表「預測使用者會做什麼」準，不代表「建議是好的」。評審很可能抓這點。
- **替代標籤**：（a）結果標籤：推薦課表執行後的隔日 readiness（HRV/RHR 相對基線、主觀疲勞），或 48 小時內無疼痛與疾病記錄；（b）專家標籤：由教練或跑步專家對候選課表排序，pairwise preference 可直接作 LTR 訓練；（c）規則一致性：與指南（如熱警戒時不排高強度）的一致率。
- **評估設計**：（1）在 demo 中誠實區分「模仿準確度」與「建議品質」兩組指標；（2）若能讓推薦帶有已知的隨機探索（例如 ε-greedy 或 Thompson sampling），日後即可做 IPS/DR 離策略評估；（3）提出 N-of-1 驗證計畫，例如在同一跑者身上交替 A/B 週，比較建議版本與自選版本的隔日恢復指標。
- 單一使用者資料下，交叉驗證需用時間序列切分（rolling-origin），避免未來資料洩漏。這是一般 ML 常識，本輪未找文獻。

### Gaps
- 沒有找到「運動課表推薦 + 離策略評估」的直接研究。
- 沒有找到專門討論「以實際行為作標籤 vs 結果標籤」的運動科學文獻；推薦系統文獻中的 exposure/selection bias 討論本輪未搜。

---

## 6. 合成運動員資料與數位孿生的效度疑慮

### Takeaway
運動科學界對合成資料的定位是「資料分享、教學、擴增」，不是「驗證」；數位孿生在運動領域仍停留在概念與分類學階段。用合成運動員資料訓練或評估模型，評審可質疑：結果只證明模型學到了產生器的假設（循環論證），沒有證明對真實跑者有效。

### Cited Findings
- 2025 年 Sports Medicine 論文 "Synthetic Data for Sharing and Exploration in High-Performance Sport: Considerations for Application"：以 synthpop 產生合成運動員監測資料的教學入門，並討論合成資料在未來研究使用時的邊界條件 — [PMC12460485](https://pmc.ncbi.nlm.nih.gov/articles/PMC12460485/)
- 2025 年 Frontiers in Sports and Active Living：以合成資料訓練的表現預測模型有時勝過真實資料基線，但作者指出框架很難轉移到生理需求不同的運動，且產生器目前不強制特徵約束 — [Frontiers](https://www.frontiersin.org/articles/10.3389/fspor.2025.1607600/full)
- 2024 年 "Digital twins in sport: Concepts, Taxonomies, Challenges and Practical Potentials"：屬概念與分類學回顧，討論挑戰與機會 — [arXiv 2407.11990](https://arxiv.org/abs/2407.11990)
- PHIA 也使用並釋出合成穿戴資料集作為評估 — [arXiv 2406.06464](https://arxiv.org/abs/2406.06464v3)

### Inferences
- **防禦方式**：（1）明確標示哪些指標來自真實 Garmin 資料、哪些來自合成資料；（2）合成資料只用於壓力測試安全門控（極端 WBGT、ACWR 突增），這正是合成資料的正當用途；（3）報告 train-on-synthetic / test-on-real（TSTR）結果，或至少比較合成與真實分佈（例如 KS 檢定、相關矩陣差異）；（4）「數位孿生」一詞容易被認為過度宣稱，建議改稱「個人化生理模型」或「模擬器」，除非有雙向資料同步與驗證。

### Gaps
- 沒有找到專門針對「跑者數位孿生效度驗證」的同儕審查研究。

---

## 附：評審問答速查（依上述證據推導）

| 可能的質疑 | 弱點 | 建議回應或改進 |
|---|---|---|
| 「El Helou 是賽事平均，怎能個人化？」 | 生態學推論、r²≈0.25、未含濕度與 WBGT | 改為族群先驗 + 個人殘差更新；改用 WBGT（Liljegren）+ Ely 2007 |
| 「ACWR 不是被證明有問題嗎？」 | Lolli/Impellizzeri/Wang 的批評 | 用非耦合或 EWMA 加暖機期；不輸出傷害機率；搭配 Foster 單調性與應變 |
| 「你的 ranker 預測的是什麼？」 | 以實際行為為標籤 = 模仿 | 結果標籤、專家 pairwise 標籤；規劃 N-of-1 / OPE |
| 「abstention 門檻怎麼來？」 | 手工門檻沒有覆蓋保證 | conformal risk control；報告 risk–coverage 曲線 |
| 「LLM 會不會亂講數字？」 | 數值幻覺 | 工具 grounding（PHIA/PHA 路線）+ 數字可追溯檢查 + HealthBench 式負分 rubric + 紅隊集 |
| 「合成資料能證明什麼？」 | 循環論證 | 只用於安全壓力測試；報告 TSTR |
