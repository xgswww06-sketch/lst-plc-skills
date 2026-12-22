#requires -Version 5.1
<#
  snapshot-commit.ps1 — 把 ST 镜像仓库的改动提交成一条快照
  用法：
    powershell -File snapshot-commit.ps1
    powershell -File snapshot-commit.ps1 -Message "12-22 改上分支步96"
    powershell -File snapshot-commit.ps1 -Repo "E:\Deepseek harness\lst-mirror-git" -Tag
  流程：mirror_export 之后调用本脚本即可（mirror_export 由 DSH 的 MCP 工具完成）。
  返回：有提交时输出最后一条 commit；无变化时输出 no changes（退出码 0）。
#>
param(
    [string]$Repo = 'E:\Deepseek harness\lst-mirror-git',
    [string]$Message = '',
    [switch]$Tag
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path (Join-Path $Repo '.git'))) { throw "不是 git 仓库: $Repo" }
Push-Location $Repo
try {
    git add -A 2>&1 | Out-Null
    $st = git status --porcelain
    if (-not $st) { Write-Output 'no changes'; exit 0 }
    if (-not $Message) { $Message = 'snapshot ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') }
    git commit -q -m $Message
    $h = git rev-parse --short HEAD
    $files = ($st | Measure-Object).Count
    Write-Output ("committed {0}  ({1} 个文件)  {2}" -f $h, $files, $Message)
    if ($Tag) {
        $tag = 'snap-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
        git tag $tag
        Write-Output "tag: $tag"
    }
} finally { Pop-Location }
