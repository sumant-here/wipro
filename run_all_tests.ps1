$ErrorActionPreference = "Stop"

Write-Host "=== 1/3 Running Backend Pytest Suite ===" -ForegroundColor Cyan
Push-Location backend
.\.venv\Scripts\python.exe -m pytest -v
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "`n=== 2/3 Running Frontend Vitest + TypeScript Build ===" -ForegroundColor Cyan
Push-Location frontend
npm.cmd test
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
npm.cmd run build
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }

Write-Host "`n=== 3/3 Running Playwright End-to-End Tests ===" -ForegroundColor Cyan
npx.cmd playwright test
$e2eCode = $LASTEXITCODE
Pop-Location
exit $e2eCode
