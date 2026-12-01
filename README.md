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

同一份虛構的 **Edge Sensor Recorder** 技術報告，三種實際輸出。數據皆為合成資料，點圖片可看完整成果。

| 完整差異 PDF | 原樣摘錄 PDF | 互動 HTML |
| --- | --- | --- |
| <a href="examples/mock-technical-report/output-preview/full-diff.pdf"><img src="examples/mock-technical-report/output-preview/full-diff.jpg" width="220" alt="完整 PDF 的紅刪綠增和上下文"></a> | <a href="examples/mock-technical-report/output-preview/focused.pdf"><img src="examples/mock-technical-report/output-preview/focused.jpg" width="220" alt="集中摘錄 PDF 保留圖表、公式與原字型"></a> | <a href="examples/mock-technical-report/output-preview/offline-preview.zip"><img src="examples/mock-technical-report/output-preview/interactive.jpg" width="220" alt="離線 HTML 展開公式原頁，並顯示來源頁連結"></a> |
| **對 AI 說**<br>「給我整份報告的行內差異，保留完整脈絡。」 | **對 AI 說**<br>「把修改區域集中起來，保留字型、公式、圖表和一點前後文。」 | **對 AI 說**<br>「給我一份能離線閱讀的 HTML，可以展開保留的原頁，也可以跳回完整 PDF。」 |
| **你會拿到**<br>按報告順序閱讀的完整差異 PDF。LaTeX 的文字修改直接以紅刪、綠增標在正文。 | **你會拿到**<br>一份集中修改片段與來源頁碼的 PDF。可以快速掃過改動，必要時回完整頁核對。 | **你會拿到**<br>可用瀏覽器離線閱讀的摘錄，可展開整頁並跳到來源 PDF。讀者無需安裝 ReportLens。 |
| [查看完整差異 PDF](examples/mock-technical-report/output-preview/full-diff.pdf) | [查看原樣摘錄 PDF](examples/mock-technical-report/output-preview/focused.pdf) | [下載完整離線示例](examples/mock-technical-report/output-preview/offline-preview.zip) · [HTML 檔案](examples/mock-technical-report/output-preview/focused.html) |

**v0.4.0 候選版預覽**：原樣摘錄 PDF 與這份互動 HTML 尚未包含在 v0.3.0 下載版。範例有 7 個局部摘錄及 5 個完整保留頁，避免裁斷公式或漏掉難以定位的修改。HTML 使用原樣圖片。下載 ZIP 後請完整解壓，開啟 `focused.html`，並將來源 PDF 放在同一資料夾，讓跳頁可用。

你可以從兩份 PDF 或 Git 中的報告版本開始。AI 可在寫作時持續更新同一個檢視視窗；
持續執行的檢視程式也能監看本機新增的報告 commit。ReportLens 使用唯讀快照，
不更動報告的工作目錄。摘要擷取採啟發式方法，表格可能分塊；核對整張圖表請回原頁或完整 diff，摘要也不保證一定減少 PDF 的總頁數。

## 開始使用

**v0.4.0 候選版新增免指令的 PDF 比較流程：**開啟 ReportLens，選擇
**Compare PDFs**，分別選取 **Before PDF** 與 **After PDF**，再選擇 **Compare**。
也可先選 **Try an example** 試用虛構報告。候選版包含 **Original excerpts**
與 Mac 的 `ReportLens.app`；下方 v0.3.0 穩定版下載尚未包含這些改動。
[候選版與原始碼安裝方式](docs/USAGE.zh-TW.md#取得-reportlens)。

已安裝 Python 3.11+ 時，也可在候選版原始碼雙擊 Mac 的 `Start-ReportLens.command`
或 Windows 的 `Start-ReportLens.cmd`；首次需連網安裝依賴，之後重用環境離線啟動。

下載適合你電腦的 **v0.3.0 穩定版**：

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-windows-x64.zip)

1. 完整解壓縮，並將資料夾內的檔案保留在一起。
2. 在 Mac 開啟 `Start-ReportLens.command`，或在 Windows 開啟 `Start-ReportLens.cmd`，
   試用虛構花園報告的示範。請保持終端機視窗執行。
3. 選擇 **Open comparison**，載入 AI 助理或協作者提供的 `.reportlens` 比較包。

下載檔案已包含 Python 與 PDF 函式庫，檢視比較包需具備瀏覽器。
v0.3.0 比較自己的 PDF 仍使用[指南](docs/USAGE.zh-TW.md)中的 CLI／AI 流程；
雙 PDF 選檔介面在 v0.4.0 候選版提供。Git／LaTeX 工作流程則需要額外工具。這些版本未經簽署，Mac 版本也未經公證，
作業系統可能要求你在首次啟動時允許執行。
選擇 **Changes only** 可專注閱讀修改；選擇 **Read inline diff** 則可閱讀完整差異報告。

[完整安裝、功能與分享說明](docs/USAGE.zh-TW.md) ·
[v0.3.0 版本說明](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)

**給 AI 助理：**[指令與持續檢視工作流程（英文）](docs/AI_WORKFLOW.md)。

分享 `.reportlens` 比較包或完整輸出資料夾，就是分享兩份完整報告，包含沒有修改的頁面。
PDF 片段裁切不是資料遮蔽。
[使用方式與限制](docs/USAGE.zh-TW.md#使用時應了解的行為) ·
[驗證紀錄](docs/VERIFICATION.md) · [MIT 授權](LICENSE)。

## 中文報告

中文報告尚未完整支援。無空格的文字可能整行被判定為修改；重新排版的 PDF 可能
將中文正文轉成圖片；merged PDF 也可能把中文檔名顯示成方框。
檔名標籤的暫時替代方式是使用 `before.pdf`、`after.pdf` 等 ASCII 檔名。
[中文報告實測與限制](docs/CHINESE_SUPPORT.md)。
