# 株ログ「ニュース監視」タブのニュース取得(zettai.py collect)を Windows タスクスケジューラに登録する(30分ごと・終日)。
# 条件に当たったニュースが新しく出たら Discord(C:\Users\yt\automation\webhooks.json の "zettai")へ通知する。
$ErrorActionPreference = 'Stop'
$taskId = 'news-watch'
$automationDir = 'C:\Users\yt\automation'
$pythonPath = 'C:\Users\yt\AppData\Local\Python\pythoncore-3.14-64\python.exe'
$pythonWindowlessPath = Join-Path (Split-Path $pythonPath) 'pythonw.exe'
$configPath = Join-Path $automationDir 'tasks.json'
$projectDir = $PSScriptRoot
foreach ($requiredPath in @($pythonPath, $pythonWindowlessPath, $configPath, (Join-Path $automationDir 'run_task.py'), (Join-Path $projectDir 'zettai.py'))) {
    if (!(Test-Path -LiteralPath $requiredPath)) { throw "Missing: $requiredPath" }
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
$entry = [pscustomobject]@{
    cwd = $projectDir.Replace('\', '/')
    python = $pythonPath.Replace('\', '/')
    steps = ,@('zettai.py', 'collect')
    add = @('docs/data_zettai/data.json')
    commit = 'Update news watch {date}'
    timeout = 300
    schedule = 'every 30 min'
}
$config | Add-Member -NotePropertyName $taskId -NotePropertyValue $entry -Force
$configText = $config | ConvertTo-Json -Depth 20
$check = $configText | ConvertFrom-Json
if ($check.$taskId.steps[0][0] -ne 'zettai.py') { throw 'Invalid step arguments' }
Copy-Item -LiteralPath $configPath -Destination ($configPath + '.bak-newswatch-' + (Get-Date -Format 'yyyyMMddHHmmss'))
[IO.File]::WriteAllText($configPath, $configText + "`n", [Text.UTF8Encoding]::new($false))
$action = New-ScheduledTaskAction -Execute $pythonWindowlessPath -Argument ('"' + (Join-Path $automationDir 'run_task.py') + '" ' + $taskId) -WorkingDirectory $automationDir
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddMinutes(7) -RepetitionInterval (New-TimeSpan -Minutes 30)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskId -TaskPath '\StockAutomation\' -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description '株ログ「ニュース監視」タブ：登録した会社・話題のニュースを30分ごとに集め、条件に当たったものをDiscordへ通知' -Force
Get-ScheduledTaskInfo -TaskName $taskId -TaskPath '\StockAutomation\'
