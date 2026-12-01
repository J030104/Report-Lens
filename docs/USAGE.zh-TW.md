# ReportLens 完整使用指南

[首頁](../README.md) · [English](USAGE.md) | [繁體中文](USAGE.zh-TW.md)

完整安裝、功能與指令說明如下。若使用原始碼安裝，請從 Report-Lens 儲存庫根目錄
執行命令；AI 自動化細節另見 [AI 工作流程指南（英文）](AI_WORKFLOW.md)。

![ReportLens — AI 撰寫，你看見改了什麼](reportlens-hero.png)

**與 AI 一起撰寫報告時，隨時看清楚改了什麼。**

程式碼審查能讓你直接檢視行內修改；一般報告重新建置後，卻往往只有一份新的 PDF，
沒有容易閱讀的修改紀錄，你得自己找出哪裡變了。ReportLens 把文字的行內差異
（inline diff），以及修改前後的完整圖表，整理成可閱讀的比較內容，讓你在報告
持續修改的過程中檢查 AI 的工作。

v0.4.0 候選版可在瀏覽器自行選取兩份 PDF，也可由 AI 助理產生比較，再在同一個
本機瀏覽器閱讀結果。完整差異保留整份報告的脈絡；
原樣修改片段集中呈現變動區域，不重新排版內容。Before／After／Diff 仍可核對原頁。
ReportLens 本身不包含 AI 模型，也不會呼叫 AI 模型。

## 選擇閱讀方式

| 閱讀方式 | 你會收到什麼 | 可用版本／輸入 |
| --- | --- | --- |
| **Full diff 完整差異** —「讓我看整份報告改了什麼。」 | 完整比較 PDF。原生 LaTeX 保留報告樣式與行內增刪；PDF-only 的 `merged` 重新排版文字，`pages` 保留原頁影像。 | v0.3.0 穩定版；兩份 PDF、Git 版本或 `.reportlens` 比較包 |
| **Original excerpts 原樣修改片段** —「集中修改與一點前後文，不要改字型排版。」 | 原生差異 PDF 的實際區域，或 PDF-only 原樣 Before／After 片段。定位不確定時保留完整頁。 | [v0.4.0 候選版](#original-excerpts)；v0.3.0 下載版不包含 |

圖表與公式是兩種閱讀方式中的內容；PDF、離線 HTML 與 `.reportlens` 是輸出／分享選擇，
不是不同的比較引擎。v0.3.0 的 **Changes only** 在本機版本保留為 **Reflowed text (legacy)**；
這個舊摘要會重新排版抽取的文字，不保留原字型與版面。

| 工作流程 | 需求與行為 |
| --- | --- |
| 比較已儲存草稿 | 兩份完成建置的 PDF，不需 Git 或 TeX，包含未 commit 的草稿。掃描件不做 OCR。 |
| 比較已提交版本 | Git 與已提交 PDF，或 LaTeX 原始碼及編譯器／套件。原生行內差異另需 latexdiff 與 Perl。 |
| AI 寫作時持續檢視 | 維持 GUI 執行，AI 在有意義的修改後比較，再用 `present` 更新視窗。 |
| 監看報告 commit | 本機 Git 設定與持續執行的 GUI；不監看未 commit 修改，也不從 GitHub 抓取更新。 |
| 尋找修改 | 原頁檢視提供篩選、搜尋、縮放與方向鍵導覽；版本選單需 Git 設定。 |
| 換電腦檢視 | 用 ReportLens 與瀏覽器開 `.reportlens`；既有比較包不需要原始碼 repo 或 TeX。 |
| 保留來源不變 | 唯讀 Git 快照與建置快取；不對報告 checkout 執行 stage、commit、push 或修改。 |

## 取得 ReportLens

從 [v0.3.0 Releases](https://github.com/J030104/Report-Lens/releases/tag/v0.3.0)
下載適合你電腦的穩定版壓縮檔，並完整解壓縮。
這些可攜版本包含重新排版的 **Changes only** 與 `digest` CLI，
**不包含**尚未發布的 **Original excerpts**／`focus` 功能：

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

### v0.4.0 候選版

候選版新增 **Compare PDFs**、**Try an example**、**Original excerpts** 與 Mac 的
`ReportLens.app`。目前仍在本機準備；新版本完成驗證並發布前，上方 v0.3.0
連結仍是已公開的穩定下載。

使用候選版可攜建置時，完整解壓縮後，在 Mac 開啟 `ReportLens.app`，或在 Windows
開啟 `Start-ReportLens.cmd`。請保持 Windows 終端機視窗執行。
Mac App 會管理本機檢視程式；結束時選擇 **ReportLens → Quit ReportLens**。
比較 PDF 不需要另外安裝 Python、Git 或 TeX。

1. 在瀏覽器選擇 **Compare PDFs**。
2. 將舊版檔案選為 **Before PDF**，新版檔案選為 **After PDF**。
3. 選擇 **Compare** 並等待結果。兩份來源檔案都不會被修改。
4. 選 **Original excerpts** 集中閱讀保留原貌的修改區域，或選 **Full diff**
   閱讀完整比較。Before／After／Diff 可檢查原頁。
5. 儲存 PDF 供一般閱讀，或選 **Save .reportlens** 留作互動檢視。

**Try an example** 開啟隨附的虛構花園報告；**Open comparison** 載入別人提供的
`.reportlens`。ReportLens 執行期間可關閉並重新開啟瀏覽器分頁；退出 App／終端機
會停止本機檢視程式。瀏覽器選取的每份 PDF 上限為 128 MiB。
加密 PDF 請先使用你信任的 PDF 應用程式另存為不需密碼的副本。

### 從原始碼安裝

先安裝 **Python 3.11+**，再 clone 或解壓縮候選版原始碼。在 checkout 根目錄，
Mac 雙擊 `Start-ReportLens.command`，Windows 雙擊 `Start-ReportLens.cmd`。
首次啟動會建立或沿用 `.venv` 並安裝 PDF 函式庫，因此需要網路；之後會重用已安裝
的環境，可離線啟動，除非 checkout 路徑或依賴設定改變。請保持啟動器的終端機執行，
Ctrl+C 可停止檢視程式。不需啟用虛擬環境，也不需更改 PowerShell 政策。

這些啟動器屬於 v0.4.0 候選版，程式發布後公開 main 才會包含。若要手動設定，
可使用下方命令；clone 命令需要 Git，也可改用下載的原始碼 ZIP。

macOS 或 Linux：

```sh
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m reportlens gui
```

Windows PowerShell：

```powershell
git clone https://github.com/J030104/Report-Lens.git
cd Report-Lens
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m reportlens gui
```

若找不到 `python3` 或 `py`，請從 [python.org](https://www.python.org/downloads/)
安裝 Python 3.11 或更新版本，再重新開啟終端機。若找不到 `git`，請安裝
[Git](https://git-scm.com/downloads)，或下載並解壓縮儲存庫的原始碼 ZIP，在該資料夾
開啟終端機，從建立虛擬環境的命令開始。Windows 若沒有 Python launcher，但
`python --version` 顯示 3.11+，可改用 `python -m venv .venv`。

請保持原始碼 GUI 的終端機執行，Ctrl+C 可停止。下次從 checkout 重新執行最後一行
即可啟動。下方命令中的 `reportlens`，在 Mac/Linux 改為
`.venv/bin/python -m reportlens`，Windows 改為
`.\.venv\Scripts\python.exe -m reportlens`；可攜版則使用 `./reportlens` 或
`.\reportlens.exe`。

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

比較視窗會直接更新；v0.4.0 候選版選擇 **Full diff**（v0.3.0 為 **Read inline diff**），
可在另一個分頁開啟目前已產生的 PDF。
已開啟的 PDF 分頁會停留在原本的版本，因此更新後請再次選取該連結。v0.3.0 若使用 `pages`
版面，連結會顯示 **Read comparison PDF**，因為該版面以連續頁面呈現比較。
`compare --json` 回傳 `summary`、`package`、`pdf` 和 `manifest`；
`present` 會等待檢視程式載入比較包後回傳 JSON。請保持 GUI 程序執行。
工作階段檔案內含本機檢視視窗的存取網址，請妥善保管，不要隨報告分享。

保持相同基準，就能檢視整個寫作階段的累積修改；也可以把已接受的版本保留為下一次
比較的基準。**Git 模式只比較已提交的內容；尚未提交的修改請使用上述直接比較 PDF
的流程。**

<a name="original-excerpts"></a>

### 原樣修改片段

**v0.4.0 候選版功能：**v0.3.0 不包含此模式。請在實際使用的候選版執行檔或
來源 checkout 核對 `reportlens focus --help`。新版本發布前，穩定版下載保持不變。

在 v0.4.0 候選版檢視視窗選擇 **Original excerpts**，集中閱讀從實際 PDF 擷取的區域，
不改變其中可見的字型、公式與版面。**Full diff** 開啟完整比較；
**Export original excerpts PDF** 儲存片段版。AI `present` 會更新檢視視窗，
已匯出的檔案則仍是當時的快照。

```sh
reportlens focus review/pdf-comparison.reportlens --output review/revision-1-focus --context-points 24 --json
```

每次選擇新的輸出目錄。產物包含 `focused.pdf`、`focused.html`、`focused.json`、
兩份完整來源 PDF，以及包內既有的 `full-diff.pdf`（若有）。PDF 重用來源字型與向量內容，
來源本來可選取的文字仍可保留；旋轉或原點偏移頁面會明確標為影像摘錄，文字不能選取。
HTML 使用內嵌原貌圖片，通常為 180 dpi，
附來源 PDF／頁碼連結與可展開的 fallback，圖片中的文字不能選取。
預設 24 points 是垂直上下文距離（72 points = 1 英吋），不是字數。
相鄰區域會合併；必要時會擴大範圍以保留完整內容。

- **原生 LaTeX：**片段來自已編譯的行內差異 PDF。本機新版比較會記錄可靠的修改定位；
  舊包缺乏這些定位時，保守保留完整報告正文頁。要取得精簡原生片段，請用本機新版
  與新的設定輸出目錄重新比較。Diff 頁碼與 Before／After 原頁碼不可混用。
- **只有 PDF：**顯示原樣 Before／After 片段，不是保留原字型的單流行內差異。
  圖形、公式線條、掃描件、頁面尺寸變動與新增／刪除頁，在邊界無法可靠判定時
  保留完整頁。來源文字原本的紅／綠顏色，本身不代表本次修改。

一般閱讀可分享 PDF；分享完整資料夾或 ZIP，才能讓離線 HTML 的來源連結持續可用。
**資料夾包含兩份完整報告；向量裁切可能保留隱藏／裁切範圍外的來源內容，不是資料遮蔽。**
舊 `.reportlens` 包仍可讀，但 v0.3.0 檢視器不會因此取得新功能。
[AI 原樣片段流程與 JSON 欄位（英文）](AI_WORKFLOW.md#original-excerpts)。

<a name="changes-only-digest"></a>

### 只看變更摘要

這是 legacy 重新排版模式，與原樣修改片段不同。

對於長報告，你可以只讀修改段落、少量前後文，以及偵測到的新舊視覺區域。
視覺分組採啟發式方法，表格可能分塊；完整物件請回原頁核對。
這是一份**由原始 PDF 重新排版而成的閱讀副本**。完整行內差異報告仍可另外取得；
若比較結果包含原生 LaTeX PDF，也會繼續保留。

此功能已包含在 **ReportLens v0.3.0 及後續版本**，可使用可攜版本或 Python 安裝。
v0.3.0 選擇 **Changes only**；v0.4.0 候選版選擇 **Reflowed text (legacy)**，
再用 **Export changes PDF** 匯出分享。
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
離線 HTML 可由 v0.4.0 候選版的 `focus` 或 v0.3.0 的 `digest` 產生；分享完整輸出資料夾或 ZIP，
才能保留來源 PDF 連結。HTML 快照不會自動隨新報告更新。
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
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python examples/make_demo.py
# With TeX, latexdiff and Perl installed:
.venv/bin/python examples/make_latex_demo.py
```

Windows 請將 `.venv/bin/python` 換成 `.\.venv\Scripts\python.exe`。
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
原樣片段保留來源外觀，但不代表中文差異定位已完整驗證。
[中文報告實測與限制](CHINESE_SUPPORT.md)。
