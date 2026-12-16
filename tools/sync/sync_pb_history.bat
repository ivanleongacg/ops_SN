@echo off
REM One-way copy of historical PB reports:
REM     N:\OPT\NAV\PB_Report  ->  <repo>\private_data\pb_history
REM
REM The source is only read. No /MOV, /MOVE, /MIR, /PURGE or /M is used, so nothing on N: is
REM moved, deleted, renamed or re-flagged, and nothing already in pb_history is deleted.
REM
REM   sync_pb_history.bat            performs the copy (double-click does this)
REM   sync_pb_history.bat LIST       list only: shows what would be copied and the total size
REM
REM Safe to re-run: files already copied and unchanged are skipped.

setlocal
set "SRC=N:\OPT\NAV\PB_Report"
set "DST=%~dp0..\..\private_data\pb_history"
set "LOGDIR=%~dp0..\..\private_data\logs"
for %%I in ("%DST%") do set "DST=%%~fI"
for %%I in ("%LOGDIR%") do set "LOGDIR=%%~fI"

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
REM /XD       "processed" folders are working copies, not broker originals
REM /XF       Office lock files
REM /MT:4     four reading threads; modest load on the file server
REM /NFL /NDL keep file and folder names out of the console; the full list goes to the log
robocopy "%SRC%" "%DST%" /E /XO /FFT /COPY:DAT /DCOPY:T /R:1 /W:5 /XJ /MT:4 ^
    /XD processed /XF "~$*" /NP /NFL /NDL /TEE /LOG:"%LOGDIR%\sync_pb_history.log" %MODE%

set "RC=%ERRORLEVEL%"
echo.
if defined MODE (
    echo LIST ONLY: nothing was copied. Run "sync_pb_history.bat" without LIST to copy.
) else (
    REM robocopy exit codes 0-7 are success; 8 or more means at least one failure
    if %RC% GEQ 8 (echo Copy finished WITH ERRORS, code %RC%. See the log.) else (echo Copy complete.)
)
echo Log: %LOGDIR%\sync_pb_history.log
pause
endlocal
