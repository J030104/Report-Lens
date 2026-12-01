# 四個寫作情境，同一份真實比較

這是一份完全虛構的英文技術報告 **Edge Sensor Recorder**：兩版各 12 頁，沒有私密資料、實測硬體或真實產品評測。ReportLens v0.3.0 實際比較這兩版後產生本文連結的成果；預覽圖是成果渲染，沒有用生成圖片代替產品輸出。

下載 [完整 ZIP](https://github.com/J030104/Report-Lens/raw/refs/heads/main/examples/mock-technical-report/mock-technical-report.zip)，解壓縮後開啟 `index.html`。四個橫向分頁可以離線切換，不需要啟動網站。成果與預覽皆可離線查看；重新下載 ZIP 或閱讀 GitHub 指南的連結需要連線。GitHub 上的 HTML 連結是檔案入口；要實際操作，請先下載完整資料夾或 ZIP。首頁提供 [繁體中文](https://github.com/J030104/Report-Lens/blob/main/README.md) / [English](https://github.com/J030104/Report-Lens/blob/main/README.en.md)。

## 這份報告改了什麼

報告保持 8 個通道、每通道 16 bit、16-byte header、每幀 32 B，以及最高 100 Hz 不變，因此資料率仍是 3,200 B/s、11.52 MB/hour。修改將緩衝區由 16 KiB 加大為 64 KiB，空緩衝區可承受的寫入停頓由 5.12 秒改為 20.48 秒，加入 CRC admission check 與 queue diagnostics，並更新 writer policy、合成延遲結果及故障測試。

25/50/100 Hz 的合成 p95 延遲由 12/20/28 ms 改為 10/14/18 ms。表格、文字和圖上的數值相同；圖的座標與 0–32 ms 範圍不變。這些延遲是指定的合成測試數據，不是從緩衝區公式推導的硬體效能。

## 1. AI 改完報告，我想讀整份 inline diff

**你對有檔案與工具執行權的 AI 說：**「請把 recorder 的緩衝區改為 64 KiB，更新 CRC 檢查、writer policy 和這組合成測試結果。改完後，讓我看整份報告的 inline diff。」

**這裡實際做了：**準備兩版完整 LaTeX source，各自編譯成功；在純合成 Git repository 保存 before/after 兩個提交，用 ReportLens 比較兩個指定提交並執行原生 LaTeX diff。

**交回：**[完整 inline diff PDF](artifacts/full-inline-diff.pdf)。紅色刪除、綠色新增呈現在同一份報告中，圖表保留完整 old/new 內容。第 5 節可讀緩衝容量公式的改動（原始報告第 5 頁；完整 diff 因新增內容會增頁）；完整原始報告見 [before](artifacts/before.pdf) / [after](artifacts/after.pdf)。

## 2. 報告很長，只看這次修改與少量前後文

**你對 AI 說：**「不用讓我把 12 頁再翻一遍。把這次修改集中起來，每處保留一點前後文，讓我能回到來源頁。」

**這裡實際做了：**對同一個 `.reportlens` 包執行 `digest`，每側保留最多 12 個未改單字作為上下文。修改內容本身不截短；視覺區域與不確定區域的完整來源頁仍保留。

**交回：**[Changes only PDF](digest/digest.pdf)、[離線 HTML](digest/digest.html)、[JSON](digest/digest.json)。摘要是由原始 PDF 擷取並重新排版的閱讀副本，不是 AI 生成的文字總結，也不是原生 LaTeX 字型版面的裁切。來源頁碼指 before/after，不一定等於完整 diff 的頁碼。本例的摘要把 executive assessment 表格拆成文字與個別視覺列，並不保證每張表格都能識別成單一完整物件；核對整張圖表請用第 3 個情境的原頁或完整 native diff。不能可靠定位的變化使用完整來源頁 fallback；PDF 放在附錄，HTML 可展開，因此總頁數不保證減少。

## 3. 核對完整流程圖、結果圖與表格

**你對 AI 說：**「請讓我核對這次流程圖、延遲圖和 stall table 改了什麼。保留整張圖的座標、箭頭和所有欄列，別只給我變動數字。」

**這裡實際做了：**從同一個比較包匯出 ReportLens `pages` 版面，保留完整變更頁；從原始 PDF 渲染完整視覺區域，做成明確標示 before/after 的並排預覽。這是完整 old/new 對照，不是像素內的圖表語意 diff，也不表示工具已判斷工程正確性。

**交回：**[完整變更原頁比較 PDF](artifacts/visual-review.pdf)，以及離線展示第 3 個分頁中的三組完整預覽：

| 項目 | 修改前 | 修改後 | 看哪裡 |
| --- | --- | --- | --- |
| 流程圖 | [第 3 頁](artifacts/before.pdf#page=3) | [第 3 頁](artifacts/after.pdf#page=3) | 七個節點、六條箭頭均保留，validation stage 增加 CRC 與 queue diagnostics。 |
| 延遲圖 | [第 9 頁](artifacts/before.pdf#page=9) | [第 9 頁](artifacts/after.pdf#page=9) | 同三個 operating points、同 0–32 ms 縱軸，對照同頁 table。 |
| Stall table | [第 10 頁](artifacts/before.pdf#page=10) | [第 10 頁](artifacts/after.pdf#page=10) | 保留 3 個情境和 5 欄，admitted + rejected = arrivals。 |

## 4. 整理給老師或同事

**你對 AI 說：**「幫我整理成可以交給老師審閱的檔案。對方不一定有裝 ReportLens，也想離線閱讀。」

**這裡實際做了：**提供同一輪比較的完整 diff、精簡摘要、離線 HTML 與互動包，放入可解壓的完整示例 ZIP。首頁的分享預覽來自真實瀏覽器顯示 HTML 的畫面。

**交回：**[完整 diff PDF](artifacts/full-inline-diff.pdf) 或 [摘要 PDF](digest/digest.pdf) 可用一般 PDF reader 開啟；`digest/digest.html` 可離線用瀏覽器閱讀（摘要的圖已內嵌），其來源 PDF 與完整 diff 連結需要同資料夾的 PDF。請分享完整 `digest/` 資料夾或本示例 ZIP，而非只傳 HTML 後期待所有連結都可用。`index.html` 還依賴 `previews/` 與 `artifacts/`，也要保留目錄結構。

[comparison.reportlens](artifacts/comparison.reportlens) 讓已安裝 ReportLens 的人互動檢視 Before/After/Diff、來源頁與 Changes only。開啟方式：

```sh
reportlens gui artifacts/comparison.reportlens
```

`.reportlens` 包含兩份完整原始報告，並非只分享修改部分。這個離線示例不含執行中 GUI 的 session token；啟動互動 viewer 會在本機另開服務。ReportLens 本身不包含 AI，外部 AI 助理負責寫作與執行工具。

## 重現實際工作

以下在本示例資料夾執行，`reportlens` 可替換為你下載的 portable executable 完整路徑。開啟產物不需 TeX；重新生成原生 LaTeX diff 需 Git、pdfLaTeX、latexdiff、Perl 及來源列出的 TeX packages。

```sh
# history.bundle 只有這份合成報告的兩個提交，沒有外部 remote。
git clone source/history.bundle report-history
reportlens compare --config reportlens.example.json --before before --after after --pdf-layout latex --json
```

從 compare JSON 取得 `package` 的實際路徑，再執行（`PACKAGE` 代表該路徑；不是固定檔名）：

```sh
reportlens digest PACKAGE --output regenerated/digest --context-words 12 --json
reportlens export PACKAGE --output regenerated/visual-review.pdf --pdf-layout pages
reportlens gui PACKAGE
```

`digest --output` 必須是尚不存在的目錄；再次生成請另取目錄名，避免混用舊結果。對未提交寫作稿可改用 PDF/PDF 比較，見 [AI 工作指南](https://github.com/J030104/Report-Lens/blob/main/docs/AI_WORKFLOW.md)。

- [Before source](source/before/report.tex) / [After source](source/after/report.tex)
- [Git bundle](source/history.bundle) / [預期修改與公式](source/expected-changes.json)
- [工具版本、提交與輸出摘要](provenance.json) / [驗收紀錄](VERIFICATION.md)

本示例只新增文件與合成素材，不更動程式，不另發新版本。中文報告支援仍有已知限制；此處以英文展示，詳見 [中文實測](https://github.com/J030104/Report-Lens/blob/main/docs/CHINESE_SUPPORT.md)。
