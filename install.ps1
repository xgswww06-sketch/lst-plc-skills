#requires -Version 5.1
<#
  install.ps1 — 把本仓库的 skills\* 安装到 DeepSeek Harness 的 skills 目录
  用法：  powershell -ExecutionPolicy Bypass -File install.ps1 [-Target <dir>] [-Force]
  默认目标：%USERPROFILE%\.dsh\skills\
  会覆盖同名 skill（同名目录先备份为 .bak_时间戳）。
#>
param(
    [string]$Target = (Join-Path $env:USERPROFILE '.dsh\skills'),
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'skills'
if (-not (Test-Path $src)) { throw "找不到 skills 源目录: $src" }
New-Item -ItemType Directory -Path $Target -Force | Out-Null

$n = 0
foreach ($d in Get-ChildItem $src -Directory) {
    $dst = Join-Path $Target $d.Name
    if (Test-Path $dst) {
        if (-not $Force) {
            $bak = "$dst.bak_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
            Move-Item $dst $bak
            Write-Host "备份旧版本 -> $bak"
        } else {
            Remove-Item $dst -Recurse -Force
        }
    }
    Copy-Item $d.FullName $dst -Recurse -Force
    Write-Host ("已安装: {0}  ->  {1}" -f $d.Name, $dst)
    $n++
}
Write-Host "完成，共 $n 个 skill。重启 DSH 会话后生效。"
