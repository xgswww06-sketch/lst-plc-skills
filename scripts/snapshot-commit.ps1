#requires -Version 5.1
<#
  snapshot-commit.ps1 — 把 ST 镜像仓库的改动提交成一条快照
  用法：
    powershell -File snapshot-commit.ps1
    powershell -File snapshot-commit.ps1 -Message "12-22 改上分支步96"
    powershell -File snapshot-commit.ps1 -Repo "E:\Deepseek harness\lst-mirror-git" -Tag
  流程：mirror_export 之后调用本脚本即可（mirror_export 由 DSH 的 MCP 工具完成）。
        每次运行会先用 build-manifest.py 重建 MANIFEST.md（内容确定，不会产生假改动）。
  返回：有提交时输出一条 commit 摘要；无变化时输出 no changes（退出码 0）。
#>
param(
    [string]$Repo = 'E:\Deepseek harness\lst-mirror-git',
    [string]$Message = '',
    [switch]$Tag
)
$ErrorActionPreference = 'Continue'
if (-not (Test-Path (Join-Path $Repo '.git'))) { throw "不是 git 仓库: $Repo" }
Push-Location $Repo
try {
    # ---- 重新生成 MANIFEST.md（有变化会一起 commit）----
    $bm = Join-Path $PSScriptRoot 'build-manifest.py'
    $pyCandidates = @(
        (Join-Path $env:USERPROFILE '.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
    )
    $py = $pyCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ((Test-Path $bm) -and $py) {
        & $py -X utf8 $bm --repo $Repo | Out-Null
    } else {
        Write-Output 'build-manifest.py 或 python 未找到：跳过 MANIFEST 重建'
    }

    git add -A 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'git add failed' }
    $st = git status --porcelain
    if (-not $st) { Write-Output 'no changes'; exit 0 }
    if (-not $Message) { $Message = 'snapshot ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') }
    git commit -q -m $Message 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'git commit failed' }
    $h = git rev-parse --short HEAD
    $files = ($st | Measure-Object).Count
    Write-Output ("committed {0}  ({1} 个文件)  {2}" -f $h, $files, $Message)
    if ($Tag) {
        $tag = 'snap-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
        git tag $tag
        Write-Output "tag: $tag"
    }
    exit 0
} finally { Pop-Location }
