@echo off
REM One-way copy of the S_N source files that are not yet in private_data:
REM
REM   1. xc's working folder     N:\OPT\Temporary_use\For Ivan\s_n            ->  private_data
REM   2. Lending fee, per day    N:\OPT\Positions\2026\2026H2\<date>\lending_fee_*.xlsx
REM                                                                           ->  private_data\lending_fee\<date>
REM   3. Administrator reports   N:\OPT\NAV\Valuation with Admin\<yyyy>\<mm>\Master Pack\Reports
REM                                                                           ->  private_data\admin\<yyyy>\<mm>\Reports
REM   4. PB account number list  N:\OPT\PB_Accounts_List\ACG_AccountNumbers_*.xlsx
REM                                                                           ->  private_data\accounts
REM
REM The sources are only read. No /MOV, /MOVE, /MIR, /PURGE or /M is used, so nothing on N: is
REM moved, deleted, renamed or re-flagged, and nothing already in private_data is deleted.
REM
REM   sync_sn_sources.bat            performs the copy (double-click does this)
REM   sync_sn_sources.bat LIST       list only: shows what would be copied and the total size
REM
REM Safe to re-run: files already copied and unchanged are skipped.
REM To take another administrator month, change ADMIN_YEAR and ADMIN_MONTH below.

setlocal
set "ADMIN_YEAR=2026"
set "ADMIN_MONTH=10"

set "SRC_SN=N:\OPT\Temporary_use\For Ivan\s_n"
set "SRC_LEND=N:\OPT\Positions\2026\2026H2"
set "SRC_ADMIN=N:\OPT\NAV\Valuation with Admin\%ADMIN_YEAR%\%ADMIN_MONTH%\Master Pack\Reports"
set "SRC_ACCT=N:\OPT\PB_Accounts_List"

set "DST=%~dp0..\..\private_data"
for %%I in ("%DST%") do set "DST=%%~fI"
set "LOGDIR=%DST%\logs"
set "LOG=%LOGDIR%\sync_sn_sources.log"

if not exist "N:\OPT\" (
    echo Source not reachable: N:\OPT
    echo Is the N: drive mapped?
    pause
    exit /b 1
)

set "MODE="
if /I "%~1"=="LIST" set "MODE=/L"
if not exist "%LOGDIR%\" mkdir "%LOGDIR%"
if exist "%LOG%" del "%LOG%"
set "WORST=0"

REM Options used in every step
REM /XO       skip a file if the local copy is newer
REM /FFT      2-second timestamp tolerance (network shares)
REM /COPY:DAT data, attributes, timestamps only (no security or owner information)
REM /DCOPY:T  keep folder timestamps
REM /R /W     few retries, so a locked file does not hang the run
REM /XJ       do not follow junctions
REM /XF       Office lock files, and the old copy of the s_n sync script kept on N:
REM /NFL /NDL keep file and folder names out of the console; the full list goes to the log
set "OPTS=/XO /FFT /COPY:DAT /DCOPY:T /R:1 /W:5 /XJ /XF ~$* sync_s_n.bat /NP /NFL /NDL /TEE /LOG+:"%LOG%" %MODE%"

echo.
echo [1/4] xc's working folder
if exist "%SRC_SN%\" (
    robocopy "%SRC_SN%" "%DST%" /E %OPTS%
    call :track
) else (
    echo   NOT FOUND: %SRC_SN%
)

echo.
echo [2/4] Lending fee files, one per dated folder
if exist "%SRC_LEND%\" (
    REM /S with a file filter copies only lending_fee files and only the folders that hold one
    robocopy "%SRC_LEND%" "%DST%\lending_fee" lending_fee_*.xlsx /S %OPTS%
    call :track
) else (
    echo   NOT FOUND: %SRC_LEND%
)

echo.
echo [3/4] Administrator reports for %ADMIN_YEAR%-%ADMIN_MONTH%
if exist "%SRC_ADMIN%\" (
    robocopy "%SRC_ADMIN%" "%DST%\admin\%ADMIN_YEAR%\%ADMIN_MONTH%\Reports" /E %OPTS%
    call :track
) else (
    echo   NOT FOUND: %SRC_ADMIN%
)

echo.
echo [4/4] PB account number list
if exist "%SRC_ACCT%\" (
    robocopy "%SRC_ACCT%" "%DST%\accounts" ACG_AccountNumbers_*.xlsx %OPTS%
    call :track
) else (
    echo   NOT FOUND: %SRC_ACCT%
)

echo.
if defined MODE (
    echo LIST ONLY: nothing was copied. Run "sync_sn_sources.bat" without LIST to copy.
) else (
    REM robocopy exit codes 0-7 are success; 8 or more means at least one failure
    if %WORST% GEQ 8 (echo Copy finished WITH ERRORS, code %WORST%. See the log.) else (echo Copy complete.)
)
echo Log: %LOG%
pause
endlocal
exit /b 0

:track
if %ERRORLEVEL% GTR %WORST% set "WORST=%ERRORLEVEL%"
exit /b 0
