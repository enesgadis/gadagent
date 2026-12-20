@echo off
setlocal EnableDelayedExpansion
cd /d C:\gadagent
if exist "C:\gadagent\.env" (
    for /f "usebackq tokens=1,* delims==" %%A in ("C:\gadagent\.env") do (
        set "K=%%A"
        set "V=%%B"
        if not "!K!"=="" if not "!K:~0,1!"=="#" (
            set "!K!=!V!"
        )
    )
)
start "" "C:\gadagent\dist\GADAgentGate\GADAgentGate.exe"
