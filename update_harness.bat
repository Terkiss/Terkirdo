@echo off
setlocal EnableDelayedExpansion

:: ============================================================================
:: Terukirdo v6.1 Harness Updater (Manifest-Tracked Differential SDK Synchronizer)
:: - Mirrors internal harness kernel directories (.agents/hooks,
::   .agents/hooks/policies, agents, scripts/harness,
::   scripts/harness/validators, scripts/self-evolution, tests/harness,
::   docs/harness, reference) and applies SHA-256 delta updates across
::   shared namespaces (.agents/skills, .agents/rules, .agents/schemas,
::   docs/archive) tracked in .agents/state/harness_manifest.json.
:: - Purges unmodified retired template files and pre-manifest legacy artifacts
::   (.agents/agents, stale root protocols v5.2~v6.0, retired docs/v2_specs, .terkirdo_pre_cache.md) safely.
:: - Preserves downstream custom skills, custom rules, custom .agents/* subdirs,
::   custom hooks.json policy keys, AGENTS.md PROJECT-CUSTOM blocks, .git,
::   project source code, README.md, MEMORY.md, docs/specs, and .agents/state.
:: ============================================================================

set "SOURCE=D:\Project\codex-flutter\newAntigravity"
set "TARGET=%~dp0"
if "%TARGET:~-1%"=="\" set "TARGET=%TARGET:~0,-1%"

set "NO_PAUSE=0"
set "CLI_TARGET="

:parse_args
if "%~1"=="" goto :args_done
if /I "%~1"=="--no-pause" (
    set "NO_PAUSE=1"
) else (
    set "CLI_TARGET=%~1"
)
shift
goto :parse_args
:args_done

if not "!CLI_TARGET!"=="" (
    set "CLI_TARGET=!CLI_TARGET:"=!"
    if "!CLI_TARGET:~-1!"=="\" set "CLI_TARGET=!CLI_TARGET:~0,-1!"
    set "TARGET=!CLI_TARGET!"
)

echo ============================================================================
echo  [Terukirdo v6.1] Harness Updater (Manifest-Tracked Differential SDK Sync)
echo ============================================================================

if not exist "%SOURCE%\scripts\harness\sync_harness.py" (
    echo [ERROR] Master template synchronizer not found at:
    echo         "%SOURCE%\scripts\harness\sync_harness.py"
    if "!NO_PAUSE!"=="0" pause
    exit /b 1
)

if /I "%TARGET%"=="%SOURCE%" (
    echo [INFO] Running inside the master template directory.
    echo Copy this .bat file into a target project folder and run it there,
    echo OR enter the target project folder path below:
    echo.
    set /p "USER_TARGET=Target Project Path: "
    if "!USER_TARGET!"=="" (
        echo [CANCELED] No target path provided.
        if "!NO_PAUSE!"=="0" pause
        exit /b 1
    )
    set "USER_TARGET=!USER_TARGET:"=!"
    if "!USER_TARGET:~-1!"=="\" set "USER_TARGET=!USER_TARGET:~0,-1!"
    set "TARGET=!USER_TARGET!"
)

if /I "%TARGET%"=="%SOURCE%" (
    echo [SKIP] Source and target are identical. Aborting.
    if "!NO_PAUSE!"=="0" pause
    exit /b 1
)

if not exist "%TARGET%" (
    echo [ERROR] Target directory does not exist: "%TARGET%"
    if "!NO_PAUSE!"=="0" pause
    exit /b 1
)

echo.
echo  * Source Template : "%SOURCE%"
echo  * Target Project  : "%TARGET%"
echo  * Sync Mode       : Manifest-Tracked Differential SDK Sync (SHA-256 delta)
echo  * Preserved       : Custom skills/rules/.agents subdirs, hooks.json custom keys,
echo                      AGENTS.md PROJECT-CUSTOM, .git, sources, README/MEMORY/specs
echo.

python -B -X utf8 "%SOURCE%\scripts\harness\sync_harness.py" --source "%SOURCE%" --target "%TARGET%"
if !ERRORLEVEL! NEQ 0 (
    echo.
    echo [WARNING] Harness update/validation reported errors. Please check output above.
    if "!NO_PAUSE!"=="0" pause
    exit /b 1
)

echo.
echo ============================================================================
echo  [SUCCESS] Terukirdo v6.1 harness differentially synchronized and verified!
echo  Note: Restart any running 'agy' CLI session in the target project.
echo ============================================================================
if "!NO_PAUSE!"=="0" pause
(copy /Y "%SOURCE%\update_harness.bat" "%TARGET%\update_harness.bat" >nul 2>&1) & exit /b 0
