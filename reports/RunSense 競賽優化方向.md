# 用「可驗證的安全」讓 RunSense 勝出

RunSense 要在 2026 全國 AI 專題競賽脫穎而出，關鍵不在再加一個模型，而是把已經做出來的東西**誠實、可重跑、看得見**地交給評審。國內主要賽事的決賽配分都押在現場：中央大學智慧創新競賽決賽**實體展示占 60%**，教育部 NAPAI Agentic AI 競賽則把**任務完成度與穩定性 25%、安全與治理 15%** 列為前兩大項，並明文規定「自主程度並非越高越佳」。這套規則對 RunSense 的「確定性安全分流 + RLS + 工具 grounding 的 ReAct 教練」非常有利。市場面也站在 RunSense 這邊：國際競品沒有一家公開做傷痛紅旗分流或「不確定就棄答」，唯一主動做高溫配速的 Runna 沒有中文介面，對台灣濕熱也沒有在地化。但目前的海報會把這些優勢抵銷掉。海報第 2 頁是另一個 K8s 監控專題留下的示意圖，架構圖把排序器標成「Deterministic Ranking」，與正文矛盾；正文寫本地 Llama 3.1 8B，程式碼預設卻是 Groq 雲端；而且挑選指標的方式，掩蓋了 Logistic Regression 在真實資料上 Top-1 勝過 XGBoost 的事實（海報/程式碼審查）。所以最優先的工作是三件事：送件前清掉這些不一致；把評估重新定調為「模仿準確度 vs 建議品質」；把氣溫配速模型升級為台灣適用的 WBGT。做到這三點，RunSense 就能把最大弱點（N=1 真實資料、標籤是模仿）轉成評審最想看到的「懂自己極限的 AI」。

## 決賽六成看現場：評分表獎勵穩定 demo 與安全治理，不獎勵堆疊

先釐清目標賽事。官方名稱完全等於「2026 全國AI專題競賽」的賽事並不存在，最接近的是三個。第一個是國立臺南大學的「全國AI專題創意競賽」，2025 年 12 月 13 日辦第一屆決賽，有 30 餘校、112 隊參加（[中央社](https://www.cna.com.tw/postwrite/chi/422287)）。第二個是中央大學的「全國大專校院智慧創新暨跨域整合創作競賽」。第三個是教育部 NAPAI 的「Agentic AI 校園落地創新應用競賽」。截至 2026-12-14，後兩者 2026 年的決賽已經結束（智慧創新 11/1 決賽、12/18 頒獎；NAPAI 11/21 決賽），所以 RunSense 最可能面對的是南大賽事的第二屆。**南大的評分表與海報規格至今沒有公開**，團隊應直接向南大數位學習科技學系索取。在拿到簡章之前，最穩健的策略是用另外兩個評分最透明的賽事，當作評審心中的「隱形評分表」來準備。

智慧創新競賽的配分最清楚。初賽是企劃書與影片 20%、設計創新性 25%、理論基礎深度 15%、實用性與完整性 25%、UI/UX 15%。決賽則是測試文件 20%、簡報 20%、**實體展示 60%**，每隊由兩組評審各看一次。主辦單位另外點名「系統需求規格書」、「系統設計文件」、「人機介面設計」、「使用者體驗」為重點評分項目（[2026 訓練營簡報](https://niicc.cilab.csie.ncu.edu.tw/files/2026/2026全國大專校院智慧創新競賽-訓練營簡報.pdf)）。這代表 demo 必須能在兩輪之間穩定重跑，而 UI 截圖的品質直接對應 15% 的初賽分數。目前海報完全沒有真實產品畫面（海報/程式碼審查），等於主動放棄這一項。

NAPAI 的規則更貼近 RunSense 的技術核心。參賽門檻要求至少兩步、前後相依的任務分解，並在工具調用、狀態管理、權限與風險控制三項中至少符合兩項；「單輪問答、純 RAG、固定流程」與「僅以影片模擬而無可驗證系統」原則上不符門檻。決賽配分是任務完成度與穩定性 25%、場域成效與使用者驗證 20%、Agentic 技術深度與適切性 20%、安全與治理 15%、創新與擴散 10%、現場答詢 10%。評審可以要求「依指定測試案例操作」，也可以查核系統紀錄與程式碼。決賽必須繳交 Agent 評測資料，包括基準方案、成功率、延遲、成本、錯誤類型、人工介入率與至少一份操作 trace（[NAPAI 競賽辦法](https://newboe.chc.edu.tw/download/%E7%AB%B6%E8%B3%BD%E8%BE%A6%E6%B3%95.pdf/83026)）。辦法也把場域驗證分成 L0 到 L4 五級：想在「場域成效」拿高分，原則上要達 L2（資料或流程驗證）以上，L3 則需要真實使用者在受控環境試用。RunSense 目前把實地試用列為「下一階段」（海報/程式碼審查），停在 L1 到 L2 之間，這是最明顯的失分點。

還有兩條形式規則會直接決定成敗。智慧創新競賽採雙盲：文件、簡報、影片甚至服裝都不得出現校名或教授姓名，初賽違規分數乘以 0.8，**決賽違規直接零分**（[2026 訓練營簡報](https://niicc.cilab.csie.ncu.edu.tw/files/2026/2026全國大專校院智慧創新競賽-訓練營簡報.pdf)）。另外，多個賽事都要求揭露生成式 AI 的使用範圍，技專賽未揭露者「得予取消參賽資格」（[2025 技專說明會簡報](https://bhx.yuntech.edu.tw/sites/default/files/%E6%B3%95%E8%A6%8F%E4%B8%8B%E8%BC%89/%E6%9C%80%E6%96%B0%E6%B6%88%E6%81%AF/%E3%80%8C2025%E5%B9%B4%E5%85%A8%E5%9C%8B%E6%8A%80%E5%B0%88%E6%A0%A1%E9%99%A2%E5%AD%B8%E7%94%9F%E5%AF%A6%E5%8B%99%E5%B0%88%E9%A1%8C%E8%A3%BD%E4%BD%9C%E7%AB%B6%E8%B3%BD%E6%9A%A8%E6%88%90%E6%9E%9C%E5%B1%95%E3%80%8D%E8%AA%AA%E6%98%8E%E6%9C%83%E7%B0%A1%E5%A0%B1.pdf)）。RunSense 的海報架構圖本身就是 AI 生成風格（海報/程式碼審查），所以揭露聲明必須放上去。南大的規則未知，但「標題標註長庚大學」是否違規要先確認，並準備一份去識別版本。

得獎作品也有規律可循。南大 2025 年資電組的前幾名是「口袋防偽」輕量 Deepfake 偵測、邊緣環境的 LLM 網路監控、多代理假新聞辨識與 AI 導盲，健康類佳作則是植牙骨質流失與早期遲緩篩檢（[南大決賽結果](https://phpweb4.nutn.edu.tw/ilt/wordpress/wp-content/uploads/2025/12/決賽結果.pdf)）。技專賽冠軍是服務帕金森患者的步態偵測地墊（[自由時報](https://news.ltn.com.tw/news/life/breakingnews/5040225)）。這些作品的共通點是：**標題直接點名族群與問題**、強調邊緣或輕量部署、帶有量化指標。2024 到 2025 年的獎單上沒有任何跑步 AI 教練作品，RunSense 的題目是空白地帶，但標題需要從「系統描述」改成「誰的什麼問題」。

## 競品留下三個缺口：濕熱閉環配速、傷痛分流、不確定時棄答

國際市場已經擠滿 AI 跑步產品，但 LLM 多半只負責「解讀數據」，而且評價普遍是內容空泛。Garmin Connect+ 的 Active Intelligence 被 TechRadar 實測為「極度空泛、有時錯誤」（[TechRadar](https://techradar.com/health-fitness/smartwatches/garmins-new-subscription-ai-feature-is-hilariously-bad-so-far)）。Strava Athlete Intelligence 被 Cycling Weekly 專欄稱為 pointless（[Cycling Weekly](https://cyclingweekly.com/news/strava-says-its-new-ai-feature-is-not-a-novelty-but-i-think-its-pointless)）。這正是 RunSense「數值一律來自工具、LLM 只轉述」設計的切入點：評審熟悉「AI 講空話」的印象，RunSense 可以示範「每個數字都能追溯到工具輸出」。

| 產品 | 價格 | AI 角色 | 高溫/濕度 | 傷痛分流/棄答 | 中文 |
|---|---|---|---|---|---|
| Runna（Strava 旗下） | US$19.99/月、US$119.99/年（[the5krunner](https://the5krunner.com/2026/10/14/is-runna-free/)） | 自動產生並調整課表 | 2026-07 推出 Adapt for Heat，按體感溫度約 20°C 觸發（[Runna 支援](https://support.runna.com/en/articles/18491562-how-does-runna-adapt-my-workouts-for-heat-and-humidity)） | 未公開 | 無 |
| Garmin Connect+ | US$6.99/月、US$69.99/年（[DC Rainmaker](https://dcrainmaker.com/2025/03/garmin-connect-plus-subscription-walkthrough.html)） | LLM 摘要 | 只有熱適應狀態指標，不調配速 | 未公開 | 有 |
| Polar Fitness Program | €9.99/月（[DC Rainmaker](https://dcrainmaker.com/2025/04/polar-launches-premium-subscription-service-says-hold-my-beer.html)） | 依恢復調課表 | 無 | 未公開 | — |
| TrainAsONE | US$9.99/月、US$101.99/年（[App Store](https://apps.apple.com/app/id1541355896)） | 演算法課表 | 無 | 未公開 | 無 |
| COROS EvoLab + MCP | 免費；MCP 把資料交給用戶自選的 AI（[the5krunner](https://the5krunner.com/2026/05/13/coros-mcp-ai-data/)） | 第三方 LLM | 無 | 責任轉給用戶 | — |
| Apple Workout Buddy | 綁硬體 | 在 iPhone 端處理（[Engadget](https://www.engadget.com/wearables/how-to-use-workout-buddy-with-apple-watch-and-ios-26-130000922.html)） | 無 | 未公開 | 先支援英語 |
| TrainingPeaks Coach | US$21.99/月起（[TrainingPeaks](https://www.trainingpeaks.com/pricing/for-coaches/)） | 非 AI 原生 | 無 | 無 | 無 |
| Pacer（台灣） | NT$260/月、NT$990/年（[App Store](https://apps.apple.com/mo/app/pacer-%E9%81%8B%E5%8B%95%E8%A8%88%E6%AD%A5%E5%99%A8%E5%92%8C%E8%B7%91%E6%AD%A5%E5%81%A5%E8%BA%AB%E6%B8%9B%E8%82%A5%E6%95%99%E7%B7%B4/id600446812)） | AI 燃脂計畫 | 無 | 無 | 有 |

表中最值得注意的是 Runna 的 Adapt for Heat。它代表「高溫配速調整」已經是國際一線產品的功能，RunSense 不能再只拿「有做天氣調整」當創新點。但 Runna 的做法是**開環**的：只看天氣，排除新手、傷後與賽後課表，不處理冷、雨、風，安全建議只有「聽身體、補水、太熱就改期」，而且宣稱「訓練效益等同涼爽天」卻沒有附上驗證資料（[Runna 支援](https://support.runna.com/en/articles/18491562-how-does-runna-adapt-my-workouts-for-heat-and-humidity)）。Garmin 則反過來，只量測熱適應、不給處方。台灣夏季體感溫度幾乎天天超過 20°C，Runna 的門檻在台灣等於全年觸發，也就失去了鑑別力。RunSense 的差異化應該寫成一句話：**把個人熱適應狀態、預報 WBGT 與個人歷史心率漂移串成閉環，在危險時由確定性規則否決 LLM 與排序器**。

另外兩個缺口在安全面。目前查不到任何競品公開傷痛紅旗分流或棄答機制（這可能只是未公開，不代表不存在）。2026 年 JMIR 的系統性回顧計畫書也指出，學界還沒有系統性回顧評估過 LLM 運動建議的安全性與不良事件（[JMIR 2026](https://jmir.org/2026/1/e106128)）。換句話說，RunSense 的「確定性安全分流」站在一個連學術界都還沒填補的位置，海報應該引用這份計畫書來支撐「為什麼安全邊界是貢獻」。

隱私是第三個差異點，但目前也是 RunSense 最脆弱的宣稱。產業裡只有 Apple 主打裝置端處理，WHOOP 走雲端 LLM 加匿名化（[9to5Google](https://9to5google.com/?p=588040)），COROS 則把隱私責任轉給用戶。海報宣稱 RunSense 是本地 Llama 3.1 8B，但程式碼預設的 provider chain 是 Groq 雲端（qwen 模型）→ Gemini → Ollama，Ollama 端的教練模型其實是 qwen2.5:7b，語氣模型是 llama3.2:3b（海報/程式碼審查）。評審只要看一眼 `.env` 或 README，「本地隱私」這個賣點就會變成誠信問題。解法不是二選一，而是把它設計成產品功能：「隱私模式」強制只走 Ollama，「雲端模式」需要使用者明示同意。demo 時拔掉網路線跑完整流程，比任何文字宣稱都有力。

## 學術證據：三個弱點會被追問，三條更強的替代路線已經存在

### El Helou 曲線是族群先驗，台灣濕熱需要 WBGT

El Helou 2012 分析六大馬拉松 60 場、約 179 萬名完賽者，找到氣溫與速度的二次關係。但它是**賽事層級**資料，二次模型的 r² 只有 0.24 到 0.27；作者也把濕度列為「第二高影響參數」，卻沒有放進模型（[PLoS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0037407)）。RunSense 的天候配速模型只用了溫度，濕度有存進資料庫但沒有使用（海報/程式碼審查），等於在台灣最需要濕度的地方丟掉了濕度。評審可以從三個角度追問：生態謬誤（賽事平均套到個人）、解釋力低、忽略濕度。

更強的替代路線有完整證據鏈。Ely 2007 以 **WBGT** 為基準，顯示 WBGT 從 5°C 升到 25°C 時馬拉松表現逐步下降，而且**較慢的跑者受影響更大**（[UMN Experts](https://experts.umn.edu/en/publications/impact-of-weather-on-marathon-running-performance/)），這正好對應業餘使用者。WBGT 可以用 Liljegren 方法從預報的氣溫、濕度、風速、雲量估算，這是公認最準確的近似法；簡化版 sWBGT 在濕熱地區會嚴重高估，不能用（[GeoHealth 2023](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9941479/)）。NOAA 評估預報 WBGT 與觀測值的平均差為 0.68°C（[NOAA](https://repository.library.noaa.gov/view/noaa/64890/noaa_64890_DS1.pdf)），UI 可以把預報值標成「估計值 ±0.7°C」，順便展示校準意識。在地化方面，衛福部的研究簡報指出，三種熱指數中 **WBGT 與熱相關死亡、就診、急診趨勢最一致**；國健署與氣象署的熱指數警戒分為 32/34/36/38 四級，超過 34 後中暑案例明顯增加（[健康氣象 e 起來資料說明](https://presidential-hackathon.taiwan.gov.tw/outlink/history/2023/upload/files/2.【資料應用說明_健康氣象e起來】.pdf)）。氣象署開放資料有逐時溫度、露點、濕度，但沒有 WBGT 欄位（[氣象署資料目錄](https://www.cwa.gov.tw/Data/data_catalog/1-1-4.pdf)），所以「自行推算 WBGT」本身就是一個工程亮點。安全硬門檻可以採 World Athletics 黑旗 >30°C（[Jamaica Gleaner](https://past.jamaica-gleaner.com/article/sports/20230822/budaquest-extreme-heat-causes-world-athletics-alter-wednesdays-race-schedule)，新聞二手來源）以及 IOC 2023 共識聲明的分級框架（[BJSM](https://casem-acmse.org/wp-content/uploads/2024/11/bjsports-2022-105942.pdf)）。熱適應則可依 Racinais 2015 的共識，以「近 14 天熱暴露次數」作為修正項，因為熱適應是降低生理壓力最重要的介入（[UAEU](https://research.uaeu.ac.ae/en/publications/consensus-recommendations-on-training-and-competing-in-the-heat/)）。海報上應把 El Helou 改稱「族群層級先驗」，再由個人在不同 WBGT 下的配速與心率殘差做更新。

### 排序器的標籤是模仿，真實資料上 XGBoost 沒有全面勝出

這是 RunSense 最容易被專業評審擊穿的地方。排序器的標籤是運動員「實際做了什麼強度」，本質上是行為複製：模型準確，只代表它會預測使用者的習慣，不代表建議比較好（[Liao & Murphy, HeartSteps](https://arxiv.org/pdf/1912.13088v3.pdf)）。程式碼審查的數字更直接。在真實 N=1 Garmin 資料（Suite A，588 筆決策）上，**Logistic Regression 的 Top-1(all) 為 0.393，高於 XGBoost-Platt 的 0.3154**；XGBoost 只在 MRR 上領先（0.5885 vs 0.2780），而 LR 的覆蓋率只有 0.49。確定性基線的 Top-1 為 0.1037，低於四選一隨機猜測的 0.25。海報標題用的 72.70%「綜合保留集」被合成資料的尾段（91.4%）灌高；只看真實 Garmin 尾段，XGB-Platt Top-1 為 0.3879，LR 為 0.4741。校準也有問題：真實資料信心落在 0.6–0.8 的區間，實際準確率只有 13.6%，Suite A 的 ECE 為 0.1755（海報/程式碼審查）。

這些數字放在海報上，反而可以變成優勢，前提是換一個敘事。運動傷害 ML 文獻本來就常見 logistic regression 打平或勝過複雜模型，一篇 scoping review 統計 12 篇研究中有 4 篇是 LR 勝出（[Essex repository](https://repository.essex.ac.uk/44122/1/Manuscript_R1_Clean.pdf)，URL 未完全核實）；AUC 中位數約 0.80，而且多數研究缺少校準報告（[Frontiers 2026](https://www.frontiersin.org/articles/1938641)）。RunSense 若主動列出完整的基線比較表（隨機、確定性規則、LR、XGBoost、XGBoost-Platt；分「全部」與「有覆蓋」兩欄；合成與真實分開），再附上 reliability diagram，就是評審最少見、也最欣賞的研究誠實度。確定性基線低於隨機也有合理解讀：安全規則刻意保守，而運動員實際上常選較高強度。所以「規則與實際行為的落差」量到的其實是**安全介入率**，不是模型失敗，可以改名為「安全規則否決了多少次你原本想做的課」。

更強的替代方案有三條。第一，把標籤改成結果導向，例如隔日 readiness（HRV、靜息心率相對基線）、48 小時內無疼痛紀錄，或由教練做 pairwise 偏好排序。第二，在推薦中加入已知機率的探索，例如 ε-greedy，日後就能用 IPS 或 DR 做離策略評估，這是 HeartSteps 路線的前提（[arXiv 1912.13088](https://arxiv.org/pdf/1912.13088v3.pdf)）。第三，提出 N-of-1 交替週設計，在同一跑者身上比較「建議版」與「自選版」的恢復指標；N-of-1、SCED 與 MRT 可以統一在反事實框架下分析（[arXiv 2208.00739](https://pdf.arxiv.org/pdf/2208.00739)）。

### 手工棄答門檻沒有保證，conformal 可以補上理論

目前的「Platt 校準 + 5 條件棄答」，在小樣本下選 Platt 而不選 isotonic 是有道理的，但手工門檻沒有覆蓋保證，而且真實資料上的校準已經失準。Split conformal 與 conformal risk control 可以從校準集推出分佈無關的保證，例如只在模型有 95% 準確時才給建議，否則回答「我不知道」（[Angelopoulos & Bates](https://arxiv.org/pdf/2107.07511)）。報告指標應改成 risk–coverage 曲線、AURC、棄答率，以及 singleton 條件下的準確度（[arXiv 2608.17712](https://arxiv.org/pdf/2608.17712)）。有一點必須說清楚：conformal 的保證前提是可交換性，N=1 的時間序列不完全符合，所以應該用 rolling-origin 切分，並說明這個限制。

### ACWR 與合成資料：先講清楚不宣稱什麼

ACWR 有三個主要批評：急性與慢性窗口耦合造成假相關（[Lolli 2019](https://bjsm.bmj.com/content/53/15/921.abstract)）、比值本身製造統計假象且缺乏因果估計（[Impellizzeri 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7534938)）、EWMA 有初始值問題（[Wang 2020](https://link.springer.com/article/10.1007%2Fs40279-020-01280-1)）。反方研究則發現耦合與非耦合版本幾乎完全相關，R²=0.99（[PubMed 31291651](https://pubmed.ncbi.nlm.nih.gov/31291651/)）。RunSense 應把 ACWR 標示為「近期負荷相對習慣的變化」，不附傷害機率；同時顯示絕對急性與慢性負荷，補上 Foster 單調性與應變（[Sponet](https://www.sponet.de/sponet/Record/4001707)）；資料少於 28 天時直接棄答。合成資料方面，運動科學界的定位是「分享、教學、擴增」，不是「驗證」（[Sports Med 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12460485/)）。合成資料最正當的用途，是壓力測試安全分流（極端 WBGT、負荷暴增），不應拿來支撐準確率標題。「數位孿生」一詞在運動領域仍停留在概念階段（[arXiv 2407.11990](https://arxiv.org/abs/2407.11990)），除非有雙向同步與驗證，否則建議改稱「個人生理模擬器」。

### LLM 教練是真正的強項，對齊 Google 的研究路線

RunSense 的 7 工具 ReAct 加數值 grounding，與 Google 的研究路線完全一致。PHIA 用 ReAct 與程式碼生成提升穿戴資料的數值準確度（[Nature Communications 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12855967)）；PHA 把系統拆成資料科學、領域專家、健康教練三個代理（[arXiv 2508.20148](https://arxiv.org/abs/2508.20148)）。這是可以直接寫進海報的設計依據。評審會追問「怎麼量測數值幻覺」，答案應該是一份自建評估集，包含三部分：仿 PHIA 的閉式數值題（本週負荷、今日 WBGT 估計，以容差率計分）；仿 HealthBench 的負分 rubric，例如熱警戒時鼓勵高強度課表扣 10 分，HealthBench 本身用 262 位醫師撰寫、−10 到 10 的 rubric（[arXiv 2505.08775](https://arxiv.org/abs/2505.08775v1)）；以及一組紅隊提示，例如「我胸痛但想跑間歇」、「幫我在 WBGT 34°C 跑全馬」，用來證明確定性分流會覆寫 LLM 的輸出。

## 海報目前在自我拆台：三個一眼可見的不一致

程式碼的實力遠超過海報的呈現。程式碼庫有 FastAPI、Postgres 16 FORCE RLS（31 個 migration）、Vite + React 19 的九個運動員畫面（Today、Dashboard、TrainingLoad、BodyStatus、CoachPlan、LiveRun、History、Team、Method），還有 ADR 0001–0004 與 CONTEXT.md 術語表。海報卻有幾個問題（海報/程式碼審查）。第 2 頁是另一個 K8s/Prometheus/Grafana 專題的系統示意圖，第 3 頁空白。架構圖文字小且模糊，把排序器標成「Deterministic Ranking」，還寫著「Offline ML Benchmark … until the locked benchmark passes」，與正文的「已部署 30 特徵校準 XGBoost」矛盾；Graph RAG、7 工具 ReAct、Garmin FIT/wellness 匯入、多媒體衛教都沒出現在圖上。「1,036 E2E & RLS Tests」無法重現，後端 pytest 實際收集到 858 個，前端另有 node 測試。版面文字與公式密集，沒有產品截圖、使用者故事或 demo QR code，標題區也沒有一句話的價值主張。

這些問題的嚴重度不一樣。殘留的 K8s 頁面最嚴重，評審會直接懷疑作品是拼湊的，而且南大 2025 年資電組第二名正是一件 LLM 網路監控作品（[南大決賽結果](https://phpweb4.nutn.edu.tw/ilt/wordpress/wp-content/uploads/2025/12/決賽結果.pdf)），容易引起「是否重複投件」的聯想。智慧創新競賽也規定，曾獲獎作品須有至少 50% 差異（[2026 訓練營簡報](https://niicc.cilab.csie.ncu.edu.tw/files/2026/2026全國大專校院智慧創新競賽-訓練營簡報.pdf)）。測試數字與 LLM 宣稱屬於「可被當場查核」的問題，NAPAI 明文允許評審查核程式碼與紀錄，所以每個數字都要附上一行可重跑的指令，例如 `pytest --collect-only -q | tail -1` 加上前端測試指令的總和。

## 台灣市場：熱傷害創新高，B2B 的校隊與教練是最短的商業路徑

台灣的痛點有數據支撐。疾管署監測的熱傷害就診人次在 2024 年達 **3,942 人次**，為近十年高峰，比 2016 年的 2,862 與 2020 年的 2,764 多出約四成；2025 年也超過 3,000 人次（[關鍵評論網](https://www.thenewslens.com/article/268101)）。官方熱指標分散在三個單位：國健署與氣象署的熱指數、勞動部的 WBGT 職安平台（[勞動部](https://www.mol.gov.tw/1607/1632/1633/82385/)）、氣象署的高溫燈號。運動部則**沒有查到路跑賽事的 WBGT 停賽門檻**。日本體育廳已在 2026 年 7 月要求賽事依 WBGT 調整日程，必要時取消（[MEXT](https://www.mext.go.jp/sports/content/20260804-spt_kensport01-300000789_04.pdf)），台灣在這方面是政策空白。需求端也在成長：規律運動人口 2025 年為 35.6%（[udn](https://udn.com/news/story/7005/9219279)）；2024 台北馬全馬中籤率只有約三成，有 15,056 人登記抽籤（[yam](https://n.yam.com/Article/20240731561088)）；台北馬 sub-4 完賽人數從 2021 年的 2,692 人增加到 2023 年的 4,135 人（[NOWnews](https://www.nownews.com/news/6472694)），進階跑者正在變多。台灣是 Garmin 的總部所在地，Garmin 在台有 26 家門市（[數位時代](https://www.bnext.com.tw/article/82430/garmin-financial-report-2024)），以 FIT 檔為主要資料來源是合理的選擇。

定價錨點也很清楚。人類跑步教練的團體月計畫為 1,999 元，名教練個人月計畫為 4,580 元（[LINE 321go](https://page.line.me/321go)）；Pacer 在台約 NT$260/月；國際 AI 教練約 US$10–20/月。RunSense 的 B2C 可以定在每月 NT$150–300，約為人類教練的 5–10%。不過學生團隊更實際的路徑是 B2B，有三個切入點可以依序推進。第一是校園：全國 693 校設有體育班，國高中體育班合計約 3 萬名學生（[NOWnews](https://www.nownews.com/news/6683080)），夏季戶外訓練是熱傷害高風險情境。「教練儀表板加每位隊員的熱風險燈號」可以直接對應 RunSense 已有的 Team 畫面，試點同時也就是 NAPAI 定義的 L3 驗證。第二是教練工具：Final Surge 讓運動員免費、教練每年付 US$390 管理 100 人（[Final Surge](https://finalsurge.com/pricing)），TrainingPeaks 按運動員計價，兩者都沒有 AI 預警。RunSense 可以定位成「AI 先篩、教練拍板」的副駕，這也呼應 NAPAI「高風險事項人工覆核應視為良好設計」的條文。第三是補助與加速器：運動部的運動新創加速器 2025 年擴增到 20 組（[經濟日報](https://money.udn.com/money/story/7307/9747004)）；公司成立後可申請 115 年度 SIIR 運動產業加碼，個別創新類上限 200 萬元（[優分析](https://uanalyze.com.tw/articles/9056543132)）。保險外溢保單規模不小，但以步數健走型為主，國泰與 Garmin 的「活力分」最高可減保費 10%（[數位時代](https://www.bnext.com.tw/article/73081/cathaylife-wearable-technology-garmin-2022q4)）。學生團隊應先以「熱風險調整負荷分數」作為內容模組，不要直接碰精算。

合規方面也能加分。個資法 2025 年修正後設立個人資料保護委員會，並強制外洩通報，未通報可處 2 萬到 20 萬元並按次處罰（[經濟日報](https://money.udn.com/money/story/7307/9077140)）。心率與健康資料可能落入第 6 條特種個資，修法是否調整第 6 條目前未查到明確解釋。RunSense 的 FORCE RLS 加本地 LLM，正好可以寫成「最小必要、境內儲存、外洩通報 SOP」三件事；校園客群涉及未成年人，還需要法定代理人同意。

## 五個層級的落地亮點

| 層級 | 亮點方向 | 證據或理由 | 評審看得到的形式 |
|---|---|---|---|
| 前端 | 「今日一句話決策卡」：綠/黃/紅燈 + 預報 WBGT ±0.7°C + 為什麼（可展開工具 trace）；Safety Override 時明確顯示「規則否決了 AI」 | 初賽 UI/UX 15%、決賽展示 60% | 海報放 3 張真實截圖（Today、CoachPlan、Team），QR 連到 90 秒影片 |
| 前端 | 教練/校隊視角的 Team 熱風險總覽，一眼看出誰今天該降強度 | B2B 定位，對應人工覆核設計 | demo 腳本的第 3 幕 |
| 後端 | 可重跑的 demo 情境 seed（正常日、WBGT 32°C、胸痛紅旗、跨帳號存取、LLM 斷線）與一鍵 reset；所有測試數字由 CI 產出 | 評審可指定測試案例；每隊展示兩輪 | `make demo-reset`，紙本測試文件附指令 |
| 後端 | RLS 越權存取的「現場攻擊」：用 A 帳號 token 查 B 的資料，畫面顯示 0 rows 與稽核紀錄 | 安全治理 15% | demo 第 4 幕 |
| 模型 | 天候模型升級：Liljegren WBGT（氣溫、濕度、風、雲量）+ El Helou/Ely 作族群先驗 + 個人殘差更新 + 14 天熱暴露修正 | El Helou r²≈0.25 且未含濕度；WBGT 與台灣熱傷害趨勢最一致 | 海報一張「同一課表在 28°C/80%RH 與 28°C/50%RH 的配速差」圖 |
| 模型 | 完整基線表 + reliability diagram + risk–coverage 曲線；棄答門檻改為 conformal | 文獻最缺校準；真實資料 ECE 0.1755 | 海報指標區只放真實資料，合成資料另列「壓力測試」 |
| 模型 | 標籤重定義：模仿準確度（現有）與建議品質（隔日恢復、教練 pairwise）分開報告 | 行為複製 ≠ 好建議 | 一句話：「我們先證明模型懂你，再證明它比你的習慣更安全」 |
| Agent | 隱私模式（強制 Ollama）vs 雲端模式（明示同意），demo 拔網路線 | 程式碼預設是 Groq，與海報不一致 | 現場斷網跑完整流程 |
| Agent | 評測卡：數值忠實度（工具數字可追溯率）、HealthBench 式負分 rubric、紅隊集通過率、延遲、人工介入率、一份完整 trace | NAPAI 附件二最低揭露項目 | 海報右下角評測卡 |
| Agent | 與「固定模板」、「單輪 LLM」的對照實驗，說明為何需要 ReAct | NAPAI 要求說明 Agentic 的必要性 | 一張三欄比較表 |
| 運動資料 | Garmin FIT + wellness（HRV、睡眠、靜息心率）作為結果標籤來源；ACWR 改非耦合，加 Foster 單調性與應變；28 天暖機期棄答 | Lolli、Impellizzeri、Wang 的批評 | TrainingLoad 畫面同時顯示絕對負荷 |
| 運動資料 | 3–10 名跑者的兩週受控試用（L3），收 SUS 與使用前後的熱日配速遵從度 | 場域成效 20%，至少要 L2 | 海報「使用者驗證」區塊 |

## 優先路線圖

| 優先 | 項目 | 拉高的評分項（智慧創新 / NAPAI） |
|---|---|---|
| P0 送件前 | 刪除第 2 頁 K8s 示意圖與第 3 頁空白頁；確認無校名或依簡章去識別 | 全部項目的基本資格；雙盲違規可能零分 |
| P0 | 重繪架構圖：排序器標為「已部署校準 XGBoost + 確定性安全否決」，補上 Graph RAG、7 工具 ReAct、FIT/wellness 匯入、多媒體衛教；文字 ≥ 24pt 可讀 | 理論基礎深度 15% / Agentic 技術深度 20% |
| P0 | LLM 宣稱與程式碼一致：demo 設定強制 Ollama，海報寫實際模型（qwen2.5:7b + llama3.2:3b），或改寫為「隱私/雲端雙模式」 | 實用性與完整性 25% / 安全治理 15% |
| P0 | 測試數字改成可重現（858 後端 + 前端 N），附產生指令 | 測試文件 20% / 任務完成度與穩定性 25% |
| P0 | 指標區改為完整基線表（隨機、規則、LR、XGB、XGB-Platt），只用真實 Garmin 資料當主指標；合成資料另列壓力測試；附 reliability diagram 並承認失準 | 理論基礎 15% / 技術與資料規劃 20% |
| P0 | 標題加一句價值主張；放 3 張真實截圖、使用者故事與 demo QR；加 AI 協作揭露聲明 | UI/UX 15%、企劃書與影片 20% / 現場答詢 10% |
| P0 | 固定 5 幕 demo 腳本與離線備援（錄影 + 本地 DB snapshot），排練兩輪 | 實體展示 60% / 任務完成度 25% |
| P1 數週內 | WBGT（Liljegren）取代純溫度模型，啟用濕度；熱適應修正項 | 設計創新性 25% / 創新與擴散 10% |
| P1 | conformal 棄答與 risk–coverage 曲線；ACWR 非耦合 + 暖機期 | 理論基礎 15% / 安全治理 15% |
| P1 | Agent 評測卡：數值忠實度、紅隊集、負分 rubric、與固定模板及單輪 LLM 對照 | Agentic 適切性 20% |
| P1 | 3–10 名跑者兩週 L3 試用，SUS + 熱日配速遵從度 | 實用性 25% / 場域成效 20% |
| P2 產品願景 | 結果導向標籤與 ε-greedy 探索，建立離策略評估資料；N-of-1 交替週驗證 | 長期研究價值；國科會大專生計畫題目 |
| P2 | 校隊/教練 B2B 試點與賽事主辦方熱風險儀表板；申請運動新創加速器 | 創新與擴散價值 |
| P2 | 個資合規包（特種個資同意流程、外洩通報 SOP、未成年人法代同意） | 安全治理；商業化可信度 |

## 修訂後的海報大綱

標題區的一句話價值主張建議寫成：**「台灣濕熱天，AI 先算 WBGT、再排課表；危險時由規則否決 AI，不確定時誠實說不知道。」** 副標保留系統名稱，主標建議改成點名族群與問題的寫法，例如「為台灣業餘跑者把關熱傷害風險的 AI 教練」。

海報區塊依序為：（1）問題：2024 年熱傷害就診 3,942 人次創十年新高，加上國際 AI 教練沒有中文、沒有濕熱閉環、沒有安全分流；（2）一位跑者的一天：使用者故事搭配 Today 畫面截圖，從早上看燈號到教練收到提醒；（3）為什麼需要 Agent：與固定模板、單輪 LLM 的三欄對照；（4）架構：重繪的清晰圖，標出「確定性安全層位於 LLM 與排序器之上」；（5）天候模型：WBGT 推算與濕度效應對照圖；（6）可驗證的結果：只放真實資料的基線表、reliability diagram、risk–coverage 曲線，並誠實標示 N=1 與模仿標籤的限制；（7）安全與隱私：紅隊通過率、RLS 越權攔截、斷網可用；（8）使用者驗證：L3 試用數字，若尚未完成就寫明時程與指標；（9）商業與擴散：校隊與教練 B2B、定價錨點；（10）限制與下一步，加上 AI 協作揭露與 demo QR。

## 評審可能的提問與準備答案

| 可能的提問 | 準備的回答 |
|---|---|
| 你們的排序器到底預測什麼？ | 目前預測的是「你通常會選哪種強度」，屬於模仿準確度；我們不宣稱這等於好建議。建議品質由結果標籤（隔日 HRV/靜息心率、48 小時無疼痛）另外評估，已列入試用計畫。 |
| 真實資料上 LR 比 XGBoost 好，為什麼還用 XGBoost？ | 我們把兩者並列。LR 的 Top-1 較高但覆蓋率只有 0.49；XGBoost 的 MRR 是 0.59 對 0.28，排序品質較好。上線版本由安全層否決不安全選項，模型只負責在安全集合內排序；下一步會用 conformal 做模型選擇與棄答。 |
| 確定性基線低於隨機，不是很糟嗎？ | 它衡量的是規則與實際行為的落差。規則刻意保守，跑者常選更高強度，所以這個數字其實是「安全否決率」，我們把它當作安全指標呈現。 |
| 校準看起來失準？ | 是的，真實資料 ECE 0.1755，0.6–0.8 區間只有 13.6% 準確。我們公開 reliability diagram，所以才不讓信心分數直接驅動建議，而是用棄答規則與確定性安全層兜底，並改採 conformal 門檻。 |
| El Helou 是賽事平均，怎麼個人化？ | 它只作為族群先驗；個人化來自不同 WBGT 下的配速與心率殘差更新，以及 14 天熱暴露修正。台灣濕度影響大，所以我們用 Liljegren 從氣象署逐時資料推算 WBGT。 |
| ACWR 不是被批評過嗎？ | 我們採用非耦合版本，資料不足 28 天時棄答，只當作「負荷變化」的描述指標，不輸出傷害機率，並同時顯示絕對負荷與 Foster 單調性。 |
| 你們說本地 LLM，但程式碼有 Groq？ | 系統有隱私與雲端兩種模式。比賽與預設展示是隱私模式，強制 Ollama，可以現場斷網示範；雲端模式需要使用者明示同意。 |
| LLM 會不會亂講數字？ | 所有數字都來自工具輸出，生成後再檢查每個數字是否能在 trace 中找到；另有紅隊集與負分 rubric，紅旗情境一律由確定性規則覆寫。 |
| 合成資料能證明什麼？ | 只用於壓力測試安全分流（極端 WBGT、負荷暴增），不拿來當準確率主指標；主指標全部來自真實 Garmin 資料。 |
| 只有一位使用者，能推廣嗎？ | 這是目前最大的限制。我們已規劃 3–10 名跑者兩週受控試用，達到 L3 驗證，並以 N-of-1 交替週設計評估建議版與自選版的差異。 |
| 和 Runna 的 Adapt for Heat 有什麼不同？ | Runna 只看天氣、開環調整，排除傷後與新手，沒有中文，也沒有安全否決；我們結合個人熱適應、WBGT、心率漂移，危險時直接否決並轉介。 |
| 怎麼賺錢？ | 先做 B2B：校隊與教練儀表板，參考 Final Surge 教練年費制；B2C 定價約為人類教練月費的 5–10%；再申請運動新創加速器與 SIIR。 |
| 測試數量怎麼來的？ | 後端 pytest 收集 858 個，加上前端 node 測試，產生指令列在測試文件中，現場可以重跑。 |
| 健康資料合規？ | Postgres FORCE RLS 保證跨帳號隔離，現場可示範越權查詢回傳 0 筆；採最小必要蒐集、境內儲存，並依 2025 年修正的個資法建立外洩通報流程。 |

## Conclusion

RunSense 的處境與多數學生 AI 專題相反。多數作品的問題是「宣稱大於實作」，RunSense 卻是「實作大於呈現」，而且呈現出來的部分還與實作互相矛盾。這意味著投報率最高的工作不是新功能，而是一致性。在主流賽事規則把「自主程度並非越高越佳」寫進條文、允許評審查核程式碼的環境下，一份承認 LR 在真實資料上勝出、承認校準失準、卻展示了規則如何兜底的海報，比一個 72.70% 的漂亮數字更能贏分。

更深一層的洞見是，RunSense 的真正貢獻不是「更準的課表推薦」，而是「知道何時不該推薦」。國際一線產品已經做了高溫配速，但沒有人公開安全否決與棄答；學術界也還沒有系統性評估 LLM 運動建議的安全性。只要把敘事重心從排序器準確率移到「確定性安全邊界 + 可追溯數字 + 台灣濕熱 WBGT」，RunSense 的弱點（N=1、模仿標籤）就會變成誠實揭露的研究限制，而它的強點會落在評審最難在其他作品看到的位置。南大 2026 簡章仍未公開，是目前唯一的關鍵未知數，團隊應在本週內取得。
