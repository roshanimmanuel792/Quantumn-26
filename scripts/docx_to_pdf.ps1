# Convert a .docx to PDF with Microsoft Word.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\docx_to_pdf.ps1 <in.docx> <out.pdf>
# Fields are deliberately not refreshed: the template's logos are INCLUDEPICTURE fields pointing at a URL,
# and refreshing them makes Word try to download the image (it hangs offline).
param([Parameter(Mandatory)][string]$In, [Parameter(Mandatory)][string]$Out)
$in = (Resolve-Path $In).Path
$out = [System.IO.Path]::GetFullPath($Out)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($in, $false, $true)  # read-only: never modify the source
    $doc.SaveAs2($out, 17)  # 17 = wdFormatPDF
    $doc.Close($false)
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
Write-Output "wrote $out"
