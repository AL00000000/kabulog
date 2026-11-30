# 株ログ「アクティビスト動向」タブの定時取得を Windows タスクスケジューラに登録する(平日18:10)。
# 休場日(祝日・年末年始)は fetch_activist.py 側で何もせず終わる。
# 事前に EDINET API v2 のキーを C:\Users\yt\automation\edinet_api_key.txt に1行で保存しておくこと。
$ErrorActionPreference = 'Stop'
$taskId = 'activist'
$automationDir = 'C:\Users\yt\automation'
$pythonPath = 'C:\Users\yt\AppData\Local\Python\pythoncore-3.14-64\python.exe'
$pythonWindowlessPath = Join-Path (Split-Path $pythonPath) 'pythonw.exe'
$configPath = Join-Path $automationDir 'tasks.json'
$keyPath = Join-Path $automationDir 'edinet_api_key.txt'
$projectDir = $PSScriptRoot
foreach ($requiredPath in @($pythonPath, $pythonWindowlessPath, $configPath, (Join-Path $automationDir 'run_task.py'), (Join-Path $projectDir 'fetch_activist.py'))) {
    if (!(Test-Path -LiteralPath $requiredPath)) { throw "Missing: $requiredPath" }
}
if (!(Test-Path -LiteralPath $keyPath) -and !$env:EDINET_API_KEY) { throw "EDINET API キーがありません: $keyPath に1行で保存してください" }
if ((Get-TimeZone).Id -ne 'Tokyo Standard Time') { throw 'Scheduler requires Japan time on this PC' }
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
$entry = [pscustomobject]@{
    cwd = $projectDir.Replace('\', '/')
    python = $pythonPath.Replace('\', '/')
    steps = ,@('fetch_activist.py')
    add = @('docs/data_activist')
    commit = 'Update activist filings for {date}'
    timeout = 900
    schedule = '18:10 weekdays JST'
}
$config | Add-Member -NotePropertyName $taskId -NotePropertyValue $entry -Force
$configText = $config | ConvertTo-Json -Depth 20
$check = $configText | ConvertFrom-Json
if ($check.$taskId.steps[0][0] -ne 'fetch_activist.py') { throw 'Invalid step arguments' }
Copy-Item -LiteralPath $configPath -Destination ($configPath + '.bak-activist-' + (Get-Date -Format 'yyyyMMddHHmmss'))
[IO.File]::WriteAllText($configPath, $configText + "`n", [Text.UTF8Encoding]::new($false))
$action = New-ScheduledTaskAction -Execute $pythonWindowlessPath -Argument ('"' + (Join-Path $automationDir 'run_task.py') + '" ' + $taskId) -WorkingDirectory $automationDir
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At '18:10'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskId -TaskPath '\StockAutomation\' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description '主要アクティビストの大量保有報告をEDINETから平日18:10に取得し、株ログのアクティビスト動向タブへ公開' -Force
Get-ScheduledTaskInfo -TaskName $taskId -TaskPath '\StockAutomation\'
