# StudyMate 停止服务（由 stop.bat 调用）
$ErrorActionPreference = 'Continue'

function Stop-ByPort([int]$Port, [string]$Name) {
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) {
        Write-Host "[ OK ] $Name 未在运行（端口 $Port 空闲）"
        return
    }
    foreach ($c in $conns) {
        $procId = $c.OwningProcess
        try {
            $p = Get-Process -Id $procId -ErrorAction Stop
            Stop-Process -Id $procId -Force -ErrorAction Stop
            Write-Host "[ OK ] 已停止 $Name：$($p.ProcessName) (PID $procId)"
        } catch {
            Write-Host "[WARN] 结束进程 $procId 失败：$($_.Exception.Message)"
        }
    }
}

Stop-ByPort -Port 8760 -Name "控制面板"

# 清理残留的 MCP Server（按命令行匹配 main.py mcp）
$mcp = Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'main\.py\s+mcp' }
if ($mcp) {
    foreach ($p in $mcp) {
        try {
            Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop
            Write-Host "[ OK ] 已停止 MCP Server (PID $($p.ProcessId))"
        } catch {
            Write-Host "[WARN] 停止 MCP PID $($p.ProcessId) 失败"
        }
    }
} else {
    Write-Host "[ OK ] 无残留 MCP Server"
}

# 结果确认
Start-Sleep -Milliseconds 800
$still = Get-NetTCPConnection -LocalPort 8760 -State Listen -ErrorAction SilentlyContinue
if ($still) {
    Write-Host "[FAIL] 端口 8760 仍被占用，请手动结束该进程"
    exit 1
}
Write-Host "[ OK ] StudyMate 服务已全部停止"
exit 0
