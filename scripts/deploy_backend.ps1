# Redeploy the backend (Vercel project "wasl-api"). The frontend redeploys by itself on `git push`; this does not.
#   powershell -ExecutionPolicy Bypass -File scripts\deploy_backend.ps1            # deploy the last commit to production
#   powershell -ExecutionPolicy Bypass -File scripts\deploy_backend.ps1 -DryRun    # stage and list files, upload nothing
# Ships exactly what is in HEAD (never .env or uncommitted edits). The image is built on Vercel, so no local Docker.
# The LLM_* / FAST_MODEL settings live in the Vercel project and are left as they are.
param([switch]$DryRun)
$ErrorActionPreference = "Stop"

$root = Split-Path $PSScriptRoot -Parent
$project = "wasl-api"; $scope = "a-26d8"
$health = "https://wasl-alpha-weld.vercel.app/api/health"   # through the frontend, so the /api proxy is checked too
$stage = Join-Path $root ".cache\deploy\wasl-api"
$cli = Join-Path $root ".cache\vercel-cli\node_modules\vercel\dist\vc.js"
$paths = "Dockerfile", ".dockerignore", "requirements.txt", "src", "scripts", "data/playbooks"

if (-not (Test-Path $cli)) {
    throw "Vercel CLI not found. Install it inside the project, then log in:`n" +
          "  npm install --prefix .cache\vercel-cli --cache .cache\npm vercel`n" +
          "  node .cache\vercel-cli\node_modules\vercel\dist\vc.js login"
}
$tmp = Join-Path $root ".cache\tmp"
New-Item -ItemType Directory -Force $tmp | Out-Null
$env:TMP = $tmp; $env:TEMP = $tmp

$commit = git -C $root log -1 --format="%h %s"
if ($LASTEXITCODE) { throw "git log failed" }
Write-Host "Backend commit: $commit"
if (git -C $root status --porcelain -- $paths) {
    Write-Warning "Uncommitted changes in backend files are NOT deployed. Commit them first if you want them live."
}
if ((git -C $root rev-parse HEAD) -ne (git -C $root rev-parse origin/main)) {
    Write-Warning "HEAD differs from origin/main, so the live frontend may be on another commit. Run: git push"
}

# fresh staging folder holding only what the Dockerfile needs
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force $stage | Out-Null
$tar = Join-Path $tmp "wasl-api.tar"
git -C $root -c core.autocrlf=false archive --format=tar -o $tar HEAD -- $paths   # keeps LF line endings
if ($LASTEXITCODE) { throw "git archive failed" }
& "$env:SystemRoot\System32\tar.exe" -xf $tar -C $stage
if ($LASTEXITCODE) { throw "extracting the staged files failed" }
Remove-Item $tar
$config = '{ "$schema": "https://openapi.vercel.sh/vercel.json", "framework": "container" }'
[IO.File]::WriteAllText((Join-Path $stage "vercel.json"), $config)   # no BOM

$vercelArgs = @($cli, "deploy", "--cwd", $stage, "--project", $project, "--scope", $scope)
if ($DryRun) {
    & node @vercelArgs --dry
    if ($LASTEXITCODE) { throw "dry run failed" }
    Write-Host "Dry run only: nothing was uploaded. Staged files: $stage"
    exit 0
}

Write-Host "Deploying to $project (production). The image build takes a few minutes..."
& node @vercelArgs --prod --yes
if ($LASTEXITCODE) { throw "deploy failed (exit $LASTEXITCODE); production still runs the previous version" }

Write-Host "Checking $health ..."
for ($i = 1; $i -le 5; $i++) {
    try {
        $h = Invoke-RestMethod $health -TimeoutSec 180   # the first request after a deploy loads the models
        if ($h.status -eq "ok" -and $h.langs -contains "en") {
            Write-Host "Backend is live: status=$($h.status) models_loaded=$($h.models_loaded) llm_configured=$($h.llm_configured)"
            Write-Host "Sessions from before this deploy are gone: press 'New project' in any open tab."
            exit 0
        }
        Write-Warning "Unexpected health response: $($h | ConvertTo-Json -Compress)"
    } catch { Write-Warning "Health check attempt ${i} failed: $($_.Exception.Message)" }
    Start-Sleep -Seconds 10
}
throw "Deployed, but $health did not report a healthy backend. Check the wasl-api logs in the Vercel dashboard."
