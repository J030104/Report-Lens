# ReportLens 完整使用指南

[首頁](../README.zh-TW.md) · [English](USAGE.md) | [繁體中文](USAGE.zh-TW.md)

完整安裝、功能與指令說明如下。若使用原始碼安裝，請從 Report-Lens 儲存庫根目錄
執行命令；AI 自動化細節另見 [AI 工作流程指南（英文）](AI_WORKFLOW.md)。

![ReportLens — AI 撰寫，你看見改了什麼](reportlens-hero.png)

**與 AI 一起撰寫報告時，隨時看清楚改了什麼。**

程式碼審查能讓你直接檢視行內修改；一般報告重新建置後，卻往往只有一份新的 PDF，
沒有容易閱讀的修改紀錄，你得自己找出哪裡變了。ReportLens 把文字的行內差異
（inline diff），以及修改前後的完整圖表，整理成可閱讀的比較內容，讓你在報告
持續修改的過程中檢查 AI 的工作。

你的程式助理負責產生比較；你在本機瀏覽器查看 **Before · After · Diff**
（修改前／修改後／差異）。選擇 **Read inline diff**，即可閱讀已產生的 PDF：
紅色刪除與綠色新增會一起顯示在同一份報告內。Before/After/Diff 也保留原始頁面，
方便查看上下文。你可以檢查完整圖表，再分享比較包或 PDF。ReportLens 提供可供
AI 助理呼叫的工具；它本身不包含 AI 模型，也不會連線呼叫 AI 模型。

## 選擇適合的檢視方式

先從你想回答的問題開始。**只看變更摘要（changes-only digest）**已可在
**v0.3.0 及後續版本**使用，下表也列出完整報告的檢視流程。

| 你想要…… | 使用方式 | 輸入／需求 |
| --- | --- | --- |
| **「AI 改了我的報告，到底改了什麼？」** | 閱讀完整行內差異：紅色刪除與綠色新增一起顯示在同一份報告內。也可用 Before/After/Diff 查看原始頁面與上下文。 | 兩份 PDF、Git 中的報告版本，或已產生的 `.reportlens` 比較包 |
| **「報告很長，只讓我看這次修改。」** | 使用[只看變更摘要](#changes-only-digest)：顯示修改段落、少量前後文，以及變動的圖表。 | ReportLens v0.3.0+；需要既有比較結果 |
| **「這張圖或表格改對了嗎？」** | 檢視修改前後的完整圖表；需要更多上下文時，可回到原始頁面。 | 比較結果；圖表偵測採用啟發式方法 |
| **「把這份審閱內容寄給老師或同事。」** | 匯出可用任何 PDF 閱讀器開啟的 PDF。對方也需要互動檢視時，再分享 `.reportlens` 比較包。 | 只有開啟比較包的收件者需要 ReportLens |
| **比較兩份已儲存的草稿** | 直接比較 PDF ↔ PDF，包含尚未提交至 Git 的草稿及掃描頁面。 | 兩份已建置完成的 PDF；不需 Git 或 TeX；不進行 OCR |
| **比較 Git 裡的既有版本** | 選擇兩個 commit、branch 或 tag，或最近兩個有修改報告的 commit。原生 LaTeX 差異保留報告的文件類別與排版。 | Git；已提交的 PDF，或 LaTeX 原始碼及 TeX、latexdiff、Perl 和所需套件 |
| **AI 寫作時持續檢視** | AI 在有意義的修改後執行比較，再用 `present` 更新同一個瀏覽器視窗。JSON 輸出提供產物路徑及變更數量。 | 兩份已建置完成的 PDF 與持續執行的檢視程式；視需要使用報告原有的建置工具 |
| **追蹤報告的新 commit** | 監看設定的本機 Git ref，自動產生比較，並略過未涉及報告路徑的 commit。 | GUI 程序必須持續執行；不監看尚未提交的修改 |
| **找到特定修改** | 篩選有變更／全部／文字／圖表／視覺變動頁面，搜尋文字、縮放，並用方向鍵導覽。 | 比較結果；版本選單另外需要 Git 設定 |
| **選擇完整 PDF 的閱讀方式** | `latex` 保留來源樣式；`merged` 重新排版可選取的文字；`pages` 保留修改前後的原始頁面影像。`auto` 對 `.tex` 選用 LaTeX，其他情況選用 merged。 | 產生原生 LaTeX 差異需要原始碼與建置工具；檢視／匯出包內既有的原生 PDF 則不需要 |
| **換一台電腦繼續檢視** | 開啟自足的 `.reportlens` 比較包，內含兩份完整報告與已產生的差異。 | ReportLens 與瀏覽器；不需原始碼儲存庫或 TeX |
| **保留報告原貌，不更動來源** | 使用唯讀 Git 快照、建置快取與本機處理。ReportLens 不會對你的報告執行 checkout、stage、commit、push 或修改。 | 僅建置你信任的原始碼儲存庫，並使用你信任的命令 |

## 取得 ReportLens

從 [v0.3.0 Releases](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)
下載適合你電腦的穩定版壓縮檔，並完整解壓縮。
這些可攜版本包含「只看變更」檢視功能與 `digest` CLI：

- [macOS — Apple silicon](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-arm64.tar.gz)
- [macOS — Intel](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-macos-x64.tar.gz)
- [Windows — x64](https://github.com/J030104/Report-Lens/releases/download/v0.3.0/ReportLens-0.3.0-windows-x64.zip)

請將解壓縮後的整個資料夾保留在一起。在 macOS 開啟 `Start-ReportLens.command`，
或在 Windows 開啟 `Start-ReportLens.cmd`，即可試用虛構花園報告的示範。
壓縮檔已包含 Python 與 PDF 函式庫：**開啟比較包、比較 PDF，或匯出已產生的
比較結果，都不需要另外安裝 Python、Git 或 TeX。**
你仍需要瀏覽器。這些版本未經簽署，Mac 版本也未經公證；作業系統可能要求你明確
允許執行。平台驗證結果與啟動細節，請參閱隨附的 `GETTING_STARTED.txt` 和版本說明。

若由 AI 或終端機操作，請在該資料夾中執行 macOS 的 `./reportlens`，或 Windows 的
`.\reportlens.exe`。下方範例以 `reportlens` 代表該執行檔，或已安裝的 Python 命令。

若要在 macOS、Windows 或 Linux 透過 Python 安裝，請使用 **Python 3.11+**：

```sh
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
python -m venv .venv
```

以 `source .venv/bin/activate`（macOS/Linux）或
`.venv\Scripts\Activate.ps1`（PowerShell）啟用環境，再執行：

```sh
python -m pip install -e .
reportlens gui examples/public-demo/latex-review.reportlens
```

## 把這套工作流程交給你的 AI 助理

設定、錯誤處理、版面選擇與限制，請參閱 [AI 工作流程指南（英文）](AI_WORKFLOW.md)。
最短的寫作循環如下：

1. 修改前先保留一份基準 PDF。每完成一組有意義的修改，就用報告既有的建置命令
   產生新版 PDF。
2. 在受管理的背景程序或另一個終端機中，啟動一次檢視程式：

   ```sh
   reportlens gui --session-file local.reportlens-session.json --output .reportlens/viewer
   ```

3. 比較基準與新版 PDF，再把回傳的 `package` 路徑送到該檢視視窗：

   ```sh
   reportlens compare --before-pdf snapshots/before.pdf --after-pdf build/report.pdf --output review --json
   reportlens present review/pdf-comparison.reportlens --session local.reportlens-session.json
   ```

比較視窗會直接更新；選擇 **Read inline diff**，可在另一個分頁開啟目前已產生的 PDF。
已開啟的 PDF 分頁會停留在原本的版本，因此更新後請再次選取該連結。若使用 `pages`
版面，連結會顯示 **Read comparison PDF**，因為該版面以連續頁面呈現比較。
`compare --json` 回傳 `summary`、`package`、`pdf` 和 `manifest`；
`present` 會等待檢視程式載入比較包後回傳 JSON。請保持 GUI 程序執行。
工作階段檔案內含本機檢視視窗的存取網址，請妥善保管，不要隨報告分享。

保持相同基準，就能檢視整個寫作階段的累積修改；也可以把已接受的版本保留為下一次
比較的基準。**Git 模式只比較已提交的內容；尚未提交的修改請使用上述直接比較 PDF
的流程。**

<a name="changes-only-digest"></a>

### 只看變更摘要

對於長報告，你可以只讀修改段落、少量前後文，以及修改前後的完整視覺區域。
這是一份**由原始 PDF 重新排版而成的閱讀副本**。完整行內差異報告仍可另外取得；
若比較結果包含原生 LaTeX PDF，也會繼續保留。

此功能已包含在 **ReportLens v0.3.0 及後續版本**，可使用可攜版本或 Python 安裝。
在檢視視窗中選擇 **Changes only**，再用 **Export changes PDF** 匯出分享。
若要從既有比較結果產生離線摘要，請執行：

```sh
reportlens digest review/pdf-comparison.reportlens --output review/revision-1-digest --context-words 30 --json
```

每次產生摘要都應選擇新的輸出目錄。命令會寫入 `digest.pdf`、`digest.html` 和
`digest.json`，並複製兩份原始 PDF，以及可取得的完整比較 PDF。一般閱讀可直接分享
`digest.pdf`；分享整個資料夾，則能保留連往完整報告的連結。
**該資料夾包含兩份完整的原始報告。**

預設會在每段修改前後各保留最多 30 個未修改的單字。這個上下文上限不會截短已修改
的文字；相鄰摘錄會合併。你可以先閱讀文字改動與完整視覺比較。無法確定的視覺變動
會先顯示簡短說明；需要時可在檢視視窗／HTML 展開完整來源頁面，或透過 PDF 內的
連結跳到來源頁面附錄。大幅改寫與附錄仍可能讓 PDF 的總頁數很多。
這份摘要不是 AI 撰寫的內容總結，不做圖表語意分析，也不進行 OCR。請參閱
[摘要工作流程與限制（英文）](AI_WORKFLOW.md#changes-only-digest)。

### 連接 Git 報告

建立 `local.reportlens.json`，填入報告的本機儲存庫與主要來源檔案：

```json
{
  "repository": "/path/to/my-report",
  "source": "report.tex",
  "tracked_paths": ["*.tex", "*.bib", "*.sty", "*.cls", "*.png", "*.jpg", "*.jpeg", "*.pdf", "*.svg", "*.eps"],
  "output_directory": ".reportlens"
}
```

若來源是已提交的 PDF，請改用 `"source": "report.pdf"` 與
`"tracked_paths": ["report.pdf"]`。輸出目錄以設定檔所在位置為基準解析。
路徑篩選應涵蓋報告的所有依賴檔案。

```sh
# Keep the viewer open; watch report commits on the local HEAD by default.
reportlens gui --config local.reportlens.json

# Generate the latest pair once, or choose explicit revisions.
reportlens compare --config local.reportlens.json --json
reportlens compare --config local.reportlens.json --before v1 --after v2 --json
```

監看預設每 15 秒檢查一次，而且只在程序執行時運作。它不監看未儲存或未提交的修改，
不從 GitHub 抓取更新，也不會安裝背景服務。使用 `--no-watch` 可停用監看。
請參閱[完整設定與建置說明（英文）](AI_WORKFLOW.md#configure-a-git-report)。

### 分享或匯出

```sh
reportlens gui review/pdf-comparison.reportlens
reportlens export review/pdf-comparison.reportlens --output review.pdf
reportlens export review/pdf-comparison.reportlens --output original-pages.pdf --pdf-layout pages
```

分享 `.reportlens` 可供互動檢視；分享 `.pdf` 則適合一般閱讀。開啟比較包不需要原始碼
儲存庫或 TeX。若包內已含原生 LaTeX PDF，預設匯出會保留該 PDF。
**分享比較包就是分享兩份完整報告，包含沒有修改的頁面。**

## 使用時應了解的行為

比較採用啟發式方法。文件若有大幅改寫、分欄、公式、特殊閱讀順序或複雜圖表，
請搭配原始頁面檢查。掃描頁面以影像比較，不進行 OCR。`merged` 會改變來源排版；
要看原始版面，請使用檢視視窗或 `pages`。原生 LaTeX 會保留報告樣式，但審閱註記
可能改變分頁，部分巨集或套件也可能需要調整。建置失敗時會回報錯誤，不會悄悄
切換成其他版面。

處理都在你的電腦上進行；檢視程式只監聽 `127.0.0.1`，並使用每次啟動產生的存取
權杖。它不是架設在網際網路上的服務。來源建置命令會以你的使用者權限執行，
不受作業系統沙箱隔離。請參閱[限制、隱私與依賴（英文）](AI_WORKFLOW.md#limits-and-trust)、
[比較包格式](FORMAT.md)與[驗證紀錄](VERIFICATION.md)。

## 開發

```sh
python -m unittest discover -s tests -v
python examples/make_demo.py
# With TeX, latexdiff and Perl installed:
python examples/make_latex_demo.py
```

設定 `REPORTLENS_TEST_LATEX=1`，即可納入原生 LaTeX 整合測試。各平台的結果與發布
檢查應記錄在[驗證紀錄](VERIFICATION.md)；只有 CI 設定檔，不能證明該平台已
通過測試。參與貢獻請參閱 [CONTRIBUTING.md](../CONTRIBUTING.md)。

本工具使用 [pdfplumber](https://github.com/jsvine/pdfplumber)、
[pypdfium2](https://github.com/pypdfium2-team/pypdfium2)、
[Pillow](https://python-pillow.github.io/) 與
[ReportLab](https://www.reportlab.com/opensource/)。
ReportLens 採用 [MIT 授權](../LICENSE)；隨附依賴保留各自的授權條款。

## 中文報告

中文報告尚未完整支援。無空格的文字可能整行被判定為修改；重新排版的 PDF 可能
將中文正文轉成圖片；merged PDF 也可能把中文檔名顯示成方框。
檔名標籤的暫時替代方式是使用 `before.pdf`、`after.pdf` 等 ASCII 檔名。
[中文報告實測與限制](CHINESE_SUPPORT.md)。
