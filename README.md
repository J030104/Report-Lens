# ReportLens

[繁體中文](README.md) | [English](README.en.md)

![ReportLens: AI writes, you see what changed](docs/reportlens-hero.png)

**與 AI 一起撰寫報告時，隨時看清楚改了什麼。**

程式碼審查能讓你直接檢視行內修改；一般報告重新建置後，卻往往只有一份新的 PDF，
沒有容易閱讀的修改紀錄，你得自己找出哪裡變了。ReportLens 把文字的行內差異，
以及修改前後的完整圖表，整理成可閱讀的比較內容，讓你在報告持續修改的過程中
檢查 AI 的工作。

AI 助理負責產生比較，你負責閱讀修改、視需要檢查原始頁面，再把 PDF 分享給別人。
所有處理都在本機進行；ReportLens 本身不包含 AI 模型，也不會連線呼叫 AI 模型。

## 寫報告時，直接對你的 AI 說

同一份虛構的 **Edge Sensor Recorder 技術報告**，兩個版本、四種真實成果，
全部由 ReportLens v0.3.0 產生。數據皆為合成資料；上方是流程示意圖，下方是實際 PDF 與 HTML 畫面。

| 看完整報告 | 只看這次修改 |
| --- | --- |
| **「更新緩衝區和測試結果後，讓我看整份報告的 inline diff。」** | **「把這次修改集中起來，保留一點前後文就好。」** |
| [![實際完整行內差異](examples/mock-technical-report/previews/full.png)](examples/mock-technical-report/artifacts/full-inline-diff.pdf) | [![實際 Changes only 摘要](examples/mock-technical-report/previews/digest.png)](examples/mock-technical-report/digest/digest.pdf) |
| AI 比較已提交的 LaTeX 版本，交回紅刪、綠增並列的報告。[查看完整 PDF](examples/mock-technical-report/artifacts/full-inline-diff.pdf)。 | AI 交回局部修改與來源頁碼，省去翻找未改段落。[查看完整摘要 PDF](examples/mock-technical-report/digest/digest.pdf)。 |
| **核對圖表** | **交給別人審閱** |
| **「這次延遲圖、流程圖和結果表格，分別改了什麼？」** | **「整理成可以交給老師審閱的檔案。」** |
| [![完整的新舊延遲結果圖](examples/mock-technical-report/previews/visuals.png)](examples/mock-technical-report/artifacts/visual-review.pdf) | [![實際離線 HTML 摘要畫面](examples/mock-technical-report/previews/share.png)](examples/mock-technical-report/digest/digest.html) |
| AI 交回完整 old/new 圖表，並附原頁入口。[查看三組完整比較](examples/mock-technical-report/artifacts/visual-review.pdf)。 | AI 交回[一般閱讀器可開的 PDF](examples/mock-technical-report/artifacts/full-inline-diff.pdf)，以及可選的[互動比較包](examples/mock-technical-report/artifacts/comparison.reportlens)。也可交回[離線 HTML 摘要](examples/mock-technical-report/digest/digest.html)；只有比較包需要 ReportLens。 |

**一次看四個情境：**[下載完整離線示例](examples/mock-technical-report/mock-technical-report.zip)，
解壓後開啟 `index.html`，用四個橫向分頁切換。離線 HTML 摘要可直接用瀏覽器閱讀；若要保留來源 PDF 回跳，請分享完整資料夾或 ZIP。
[修改前 PDF](examples/mock-technical-report/artifacts/before.pdf) · [修改後 PDF](examples/mock-technical-report/artifacts/after.pdf) ·
[源檔、實際操作與結果](examples/mock-technical-report/README.md)。
你的 AI 助理需能存取檔案並執行工具；ReportLens 本身不負責撰寫或判斷報告內容。

你可以從兩份 PDF 或 Git 中的報告版本開始。AI 可在寫作時持續更新同一個檢視視窗；
持續執行的檢視程式也能監看本機新增的報告 commit。ReportLens 使用唯讀快照，
不更動報告的工作目錄。摘要擷取採啟發式方法，表格可能分塊；核對整張圖表請回原頁或完整 diff，摘要也不保證一定減少 PDF 的總頁數。

## 開始使用

下載適合你電腦的 **v0.3.0 穩定版**：

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-windows-x64.zip)

1. 完整解壓縮，並將資料夾內的檔案保留在一起。
2. 在 Mac 開啟 `Start-ReportLens.command`，或在 Windows 開啟 `Start-ReportLens.cmd`，
   試用虛構花園報告的示範。請保持終端機視窗執行。
3. 選擇 **Open comparison**，載入 AI 助理或協作者提供的 `.reportlens` 比較包。

下載檔案已包含 Python 與 PDF 函式庫。檢視比較包或比較 PDF 只需另外具備瀏覽器；
Git／LaTeX 工作流程則需要額外工具。這些版本未經簽署，Mac 版本也未經公證，
作業系統可能要求你在首次啟動時允許執行。
選擇 **Changes only** 可專注閱讀修改；選擇 **Read inline diff** 則可閱讀完整差異報告。

[完整安裝、功能與分享說明](docs/USAGE.zh-TW.md) ·
[v0.3.0 版本說明](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)

**給 AI 助理：**[指令與持續檢視工作流程（英文）](docs/AI_WORKFLOW.md)。

分享 `.reportlens` 比較包就是分享兩份完整報告，包含沒有修改的頁面。
[使用方式與限制](docs/USAGE.zh-TW.md#使用時應了解的行為) ·
[驗證紀錄](docs/VERIFICATION.md) · [MIT 授權](LICENSE)。

## 中文報告

中文報告尚未完整支援。無空格的文字可能整行被判定為修改；重新排版的 PDF 可能
將中文正文轉成圖片；merged PDF 也可能把中文檔名顯示成方框。
檔名標籤的暫時替代方式是使用 `before.pdf`、`after.pdf` 等 ASCII 檔名。
[中文報告實測與限制](docs/CHINESE_SUPPORT.md)。
