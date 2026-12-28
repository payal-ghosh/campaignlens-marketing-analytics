# Recalculate an exported workbook in Microsoft Excel and compare it with the SQL totals.
# Usage: powershell -File tests\check_excel.ps1 exports\demo\workbook.xlsx
param([Parameter(Mandatory)][string]$Workbook)
$excel = New-Object -ComObject Excel.Application
$excel.DisplayAlerts = $false
$failed = 0
try {
    $book = $excel.Workbooks.Open((Resolve-Path $Workbook).Path, 0, $true)
    $excel.CalculateFull()
    $sheet = $book.Worksheets.Item("Check")
    foreach ($row in 2..12) {
        $match = $sheet.Cells.Item($row, 4).Value2
        "{0,-12} SQL {1,-18} Excel {2,-18} {3}" -f $sheet.Cells.Item($row, 1).Text, $sheet.Cells.Item($row, 2).Value2, $sheet.Cells.Item($row, 3).Value2, $match
        if ($match -ne $true) { $failed++ }
    }
    $book.Close($false)
} finally {
    $excel.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
exit $failed
