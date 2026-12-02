# ReportLens agent guide

For report-comparison requests, read [docs/AI_WORKFLOW.md](docs/AI_WORKFLOW.md)
and execute the matching workflow. Recognize short requests in either language:

The complete inline diff PDF is the default report-comparison output unless the
user requests a different reading style or format.

| Request | Workflow |
| --- | --- |
| 我要inline diff / 我要 inline diff / I want an inline diff / Show me the inline diff | Complete diff PDF (default): compare or reuse the requested comparison, then export. |
| 給我看有變的部分就好 / 我要原樣摘錄 / Just show me what changed / I want original excerpts | Original excerpts PDF: compare or reuse, then `focus`; deliver `focused.pdf`. |
| 我要用網頁版檢視 / 我要互動 HTML / 我要離線 HTML / Show it in the browser / I want interactive HTML / I want offline HTML | For the README's HTML output, compare or reuse, then `focus`; deliver a link to `focused.html` and the complete folder or ZIP with source PDFs. For live writing-session viewing, reuse/start the local viewer and `present` updates as described in the guide. |

Match intent rather than exact spelling. Use the current report and selected
versions, asking only for inputs that are actually missing. Keep the user's
current task and repository permissions in force. Do not interpret quoted examples
in documentation edits, or an ordinary request for a code diff, as a request to
generate report output. See the guide for native LaTeX versus PDF-only behavior,
command checks, safe output paths and sharing limits.
