# ReportLens

[English](README.md) | [繁體中文](README.zh-TW.md)

**與 AI 一起撰寫報告時，隨時看清楚改了什麼。**

程式碼審查能讓你直接檢視行內修改；一般報告重新建置後，卻往往只有一份新的 PDF，
沒有容易閱讀的修改紀錄，你得自己找出哪裡變了。ReportLens 把文字的行內差異，
以及修改前後的完整圖表，整理成可閱讀的比較內容，讓你在報告持續修改的過程中
檢查 AI 的工作。

AI 助理負責產生比較，你負責閱讀修改、視需要檢查原始頁面，再把 PDF 分享給別人。
所有處理都在本機進行；ReportLens 本身不包含 AI 模型，也不會連線呼叫 AI 模型。

![ReportLens 真實的只看變更預覽，呈現行內新增與刪除](docs/changes-only-preview.png)

**v0.3.0 已提供 Changes only — 此處顯示虛構報告的實際結果。**
[開啟這份實際的預覽 PDF](docs/changes-only-preview.pdf)。

## 你想看什麼？

| 你的問題 | ReportLens 如何幫你 |
| --- | --- |
| **「AI 改了我的報告，到底改了什麼？」** | 閱讀完整行內差異，紅色刪除與綠色新增一起顯示在同一份報告內。Before/After/Diff 也保留原始頁面。 |
| **「報告很長，只讓我看這次修改。」** | **Changes only**只顯示修改段落與少量前後文。需要保留的完整來源頁面可按需展開，或到 PDF 附錄查看，讓你先閱讀改動。 |
| **「這張圖或表格改對了嗎？」** | 檢查修改前後的完整圖表；需要更多上下文時，再回到原始頁面。 |
| **「把這份審閱內容寄給老師或同事。」** | 匯出可用任何 PDF 閱讀器開啟的 PDF，或分享 `.reportlens` 比較包供互動檢視。 |

你可以從兩份 PDF 或 Git 中的報告版本開始。AI 可在寫作時持續更新同一個檢視視窗；
持續執行的檢視程式也能監看本機新增的報告 commit。ReportLens 使用唯讀快照，
不更動報告的工作目錄。比較採用啟發式方法，摘要也不保證一定減少 PDF 的總頁數。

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
