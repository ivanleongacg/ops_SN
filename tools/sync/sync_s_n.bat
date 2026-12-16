@echo off
REM One-way copy of xc's working folder:
REM     N:\OPT\Temporary_use\For Ivan\s_n  ->  <repo>\private_data
REM
REM The source is only read. No /MOV, /MOVE, /MIR, /PURGE or /M is used, so nothing on N: is
REM moved, deleted, renamed or re-flagged, and nothing already in private_data (keys, lookup
REM and so on) is deleted.
REM
REM   sync_s_n.bat            performs the copy (double-click does this)
REM   sync_s_n.bat LIST       list only: shows what would be copied and the total size
REM
REM Safe to re-run: files already copied and unchanged are skipped.
REM sync_sn_sources.bat also runs this copy as its first step.

setlocal
set "SRC=N:\OPT\Temporary_use\For Ivan\s_n"
set "DST=%~dp0..\..\private_data"
for %%I in ("%DST%") do set "DST=%%~fI"
set "LOGDIR=%DST%\logs"

if not exist "%SRC%\" (
    echo Source not reachable: %SRC%
    echo Is the N: drive mapped?
    pause
    exit /b 1
)

set "MODE="
if /I "%~1"=="LIST" set "MODE=/L"
if not exist "%LOGDIR%\" mkdir "%LOGDIR%"

REM /E        subfolders, including empty ones
REM /XO       skip a file if the local copy is newer
REM /FFT      2-second timestamp tolerance (network shares)
REM /COPY:DAT data, attributes, timestamps only (no security or owner information)
REM /DCOPY:T  keep folder timestamps
REM /R /W     few retries, so a locked file does not hang the run
REM /XJ       do not follow junctions
REM /XF       Office lock files, and the old copy of this script kept on N:
REM /NFL /NDL keep file and folder names out of the console; the full list goes to the log
robocopy "%SRC%" "%DST%" /E /XO /FFT /COPY:DAT /DCOPY:T /R:2 /W:5 /XJ ^
    /XF "~$*" sync_s_n.bat /NP /NFL /NDL /TEE /LOG:"%LOGDIR%\sync_s_n.log" %MODE%

set "RC=%ERRORLEVEL%"
echo.
if defined MODE (
    echo LIST ONLY: nothing was copied. Run "sync_s_n.bat" without LIST to copy.
) else (
    REM robocopy exit codes 0-7 are success; 8 or more means at least one failure
    if %RC% GEQ 8 (echo Copy finished WITH ERRORS, code %RC%. See the log.) else (echo Copy complete.)
)
echo Log: %LOGDIR%\sync_s_n.log
pause
endlocal
