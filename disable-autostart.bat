@echo off
REM Stop SwarmHub.exe (and the old MinerDashboard.exe entry) from starting automatically at sign-in.
start "" "%~dp0SwarmHub.exe" --autostart off
