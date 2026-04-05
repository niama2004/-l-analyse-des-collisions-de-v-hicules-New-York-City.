@echo off
REM ============================================================================
REM PROJET SID — NYC Motor Vehicle Collisions
REM run_etl.bat — Script de lancement pour Windows Task Scheduler
REM ============================================================================

SET SCRIPT_DIR=C:\Users\dell\Desktop\projects\SID
SET PYTHON_EXE=%SCRIPT_DIR%\env\Scripts\python.exe
SET SCRIPT_NAME=auto_update.py
SET LOG_DIR=%SCRIPT_DIR%\logs

REM Créer le dossier logs si nécessaire
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

REM Timestamp pour le log
SET TIMESTAMP=%date:~-4%%date:~3,2%%date:~0,2%_%time:~0,2%%time:~3,2%%time:~6,2%
SET TIMESTAMP=%TIMESTAMP: =0%

echo ============================================
echo Démarrage ETL — %TIMESTAMP%
echo ============================================

REM Activer l'environnement virtuel
call "%SCRIPT_DIR%\env\Scripts\activate.bat"

REM Lancement du script Python
%PYTHON_EXE% "%SCRIPT_DIR%\%SCRIPT_NAME%" >> "%LOG_DIR%\task_scheduler_%TIMESTAMP%.log" 2>&1

IF %ERRORLEVEL% EQU 0 (
    echo ETL terminé avec succès.
) ELSE (
    echo ERREUR ETL — Code : %ERRORLEVEL%
)
echo ============================================