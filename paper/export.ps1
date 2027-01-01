$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $document = $word.Documents.Open((Resolve-Path -LiteralPath "paper/ParetoBench-WA.docx").Path, $false, $true)
    try {
        $document.ExportAsFixedFormat((Join-Path (Resolve-Path paper).Path "ParetoBench-WA.pdf"), 17)
    } finally { $document.Close(0) }
} finally { $word.Quit(0) }
