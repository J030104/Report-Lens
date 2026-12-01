# Preview provenance

`full.png` and `digest.png` are crops of the actual generated PDFs. `visuals.png`,
`diagram.png` and `table.png` place complete original-PDF visuals side by side,
with Before/After source-page labels outside the crops. The chart uses the same
0-32 ms scale in both versions. No report content was redrawn.

`share.png` is a real Microsoft Edge rendering of the generated digest HTML.
The browser automation accepts HTTP(S), so that screenshot was taken through a
temporary loopback server, not a file:// automation test. The delivered files
have no CDN/fetch dependency and keep all PDF targets beside the HTML.

Source pages: full PDF page 2, digest PDF page 1, original diagram page 3,
original chart page 9, original table page 10. All content is synthetic.
