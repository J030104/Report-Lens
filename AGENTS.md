# ReportLens agent guide

For report-comparison requests, read [docs/AI_WORKFLOW.md](docs/AI_WORKFLOW.md)
and execute the matching workflow. Recognize short requests in either language:

| Request | Workflow |
| --- | --- |
| 我要 inline diff / I want an inline diff / Show me the inline diff | Complete diff PDF: compare or reuse the requested comparison, then export. |
| 我要原樣摘錄 / I want original excerpts | Original excerpts PDF: compare or reuse, then `focus`; deliver `focused.pdf`. |
| 我要互動 HTML / 我要離線 HTML / I want interactive HTML / I want offline HTML | Offline original-excerpts HTML: compare or reuse, then `focus`; deliver the complete output folder or ZIP with `focused.html` and source PDFs. |

Match intent rather than exact spelling. Use the current report and selected
versions, asking only for inputs that are actually missing. Keep the user's
current task and repository permissions in force. Do not interpret quoted examples
in documentation edits, or an ordinary request for a code diff, as a request to
generate report output. See the guide for native LaTeX versus PDF-only behavior,
command checks, safe output paths and sharing limits.
