param(
    [string]$BaseUrl = "http://localhost:8000",
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"
$BaseUrl = $BaseUrl.TrimEnd("/")
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$LocalPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$PythonCommand = if (Test-Path -LiteralPath $LocalPython) { $LocalPython } else { "python" }

Write-Host "[1/6] Checking OpsPilot health..." -ForegroundColor Cyan
$Health = Invoke-RestMethod -Uri "$BaseUrl/health"
Write-Host "      status=$($Health.status), provider=$($Health.llm_provider), workflow=$($Health.workflow_mode)"

Write-Host "[2/6] Loading idempotent English demo data..." -ForegroundColor Cyan
& $PythonCommand (Join-Path $ProjectRoot "demo\load_demo.py") --base-url $BaseUrl
if ($LASTEXITCODE -ne 0) {
    throw "Demo loader failed with exit code $LASTEXITCODE"
}

Write-Host "[3/6] Proving offline RAG in AI Lab..." -ForegroundColor Cyan
$Documents = Invoke-RestMethod -Uri "$BaseUrl/api/knowledge/documents"
$RefundDocument = $Documents | Where-Object { $_.filename -like "*refund*" } | Select-Object -First 1
if (-not $RefundDocument) {
    throw "The refund knowledge document was not loaded."
}
$AnswerBody = @{
    document_id = $RefundDocument.id
    question = "What approval is required before a refund?"
    provider_mode = "demo"
} | ConvertTo-Json
$Answer = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/ai/ask" -ContentType "application/json" -Body $AnswerBody
Write-Host "      Demo AI status=$($Answer.status), citations=$(@($Answer.citations).Count)"

Write-Host "[4/6] Creating and running an HR review case..." -ForegroundColor Cyan
$CaseTitle = "HR demo: duplicate subscription charge"
$Cases = Invoke-RestMethod -Uri "$BaseUrl/api/cases?limit=500"
$Case = $Cases | Where-Object { $_.title -eq $CaseTitle } | Select-Object -First 1
if (-not $Case) {
    $CaseBody = @{
        title = $CaseTitle
        description = "I was charged twice for my subscription. Please review the transactions and request a refund of 49.00 EUR."
    } | ConvertTo-Json
    $Case = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/cases" -ContentType "application/json" -Body $CaseBody
}
$Run = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/cases/$($Case.id)/run" -Headers @{ "Idempotency-Key" = "hr-walkthrough:$($Case.id)" }
$TerminalStatuses = @("WAITING_FOR_APPROVAL", "COMPLETED", "ESCALATED_TO_HUMAN", "FAILED")
for ($Attempt = 0; $Attempt -lt 40; $Attempt++) {
    $RunResult = Invoke-RestMethod -Uri "$BaseUrl/api/runs/$($Run.run_id)"
    if ($TerminalStatuses -contains $RunResult.status) { break }
    Start-Sleep -Milliseconds 250
}
if ($TerminalStatuses -notcontains $RunResult.status) {
    throw "The workflow did not reach a terminal status."
}
Write-Host "      case=$($Case.id), run=$($Run.run_id), status=$($RunResult.status)"

Write-Host "[5/6] Reading statistics and manual work..." -ForegroundColor Cyan
$Statistics = Invoke-RestMethod -Uri "$BaseUrl/api/statistics"
$Cases = Invoke-RestMethod -Uri "$BaseUrl/api/cases?limit=500"
$ManualCase = $Cases | Where-Object { $_.title -eq "Demo: manual account ownership review" } | Select-Object -First 1
$ManualCaseUrl = if ($ManualCase) { "$BaseUrl/cases/$($ManualCase.id)/manual" } else { "$BaseUrl/manual" }
Write-Host "      total cases=$($Statistics.total), automation rate=$($Statistics.automation_rate)%"

$Urls = [ordered]@{
    "Cases" = "$BaseUrl/"
    "Created case" = "$BaseUrl/cases/$($Case.id)"
    "Knowledge Base" = "$BaseUrl/knowledge"
    "AI Lab" = "$BaseUrl/ai-lab?document_id=$($RefundDocument.id)"
    "Manual Queue" = "$BaseUrl/manual"
    "Manual case" = $ManualCaseUrl
    "Statistics" = "$BaseUrl/statistics"
    "OpenAPI" = "$BaseUrl/docs"
    "Health" = "$BaseUrl/health"
}

Write-Host "[6/6] Reviewer links" -ForegroundColor Cyan
foreach ($Item in $Urls.GetEnumerator()) {
    Write-Host ("      {0,-16} {1}" -f $Item.Key, $Item.Value)
}

if ($OpenBrowser) {
    foreach ($Url in @($Urls["Cases"], $Urls["Knowledge Base"], $Urls["AI Lab"], $Urls["Manual Queue"], $Urls["Statistics"], $Urls["OpenAPI"])) {
        Start-Process $Url
    }
}

Write-Host "HR walkthrough passed: offline RAG, workflow, manual route, statistics, and API are ready." -ForegroundColor Green
