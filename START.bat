@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title Talaash Voice PC Agent
echo ================================================
echo   Talaash Voice PC Agent - DeepSeek V4.1 Flash
echo ================================================
echo.

rem ---- Python dhoondo (py launcher pehle - Microsoft Store wala stub avoid) ----
set PYCMD=
py -3 --version >nul 2>&1
if not errorlevel 1 set PYCMD=py -3
if not defined PYCMD (
  python --version >nul 2>&1
  if not errorlevel 1 set PYCMD=python
)
if not defined PYCMD (
  echo ERROR: Python nahi mila. python.org se Python install karke
  echo "Add python.exe to PATH" tick karen, phir START dobara chalayen.
  pause
  exit /b 1
)
echo Python mil gaya: %PYCMD%
echo.

rem ---- API key: pehli dafa paste karen, phir khud yaad rahegi ----
if exist ".openrouter_key.txt" (
  set /p OPENROUTER_API_KEY=<.openrouter_key.txt
  echo API key mil gayi ^(saved wali^).
) else (
  echo OpenRouter wali API key yahan paste karke Enter dabayen:
  set /p OPENROUTER_API_KEY=
  set OPENROUTER_API_KEY=!OPENROUTER_API_KEY: =!
  >".openrouter_key.txt" echo !OPENROUTER_API_KEY!
  findstr /x /c:".openrouter_key.txt" .gitignore >nul 2>&1
  if errorlevel 1 >>".gitignore" echo .openrouter_key.txt
  echo Key save ho gayi. Ye file kisi ko mat bhejna, GitHub par mat dalna.
)
echo.

rem ---- Talaash project folder khud dhoondo ----
set TALAASH_PROJECT_DIR=
for %%D in (
  "%USERPROFILE%\App_Project-main"
  "%USERPROFILE%\App_Project"
  "%USERPROFILE%\Documents\App_Project-main"
  "%USERPROFILE%\Documents\App_Project"
  "%USERPROFILE%\Desktop\App_Project-main"
  "%USERPROFILE%\Desktop\App_Project"
  "%USERPROFILE%\AndroidStudioProjects\App_Project-main"
  "%USERPROFILE%\AndroidStudioProjects\App_Project"
) do (
  if not defined TALAASH_PROJECT_DIR if exist "%%~D\lib" set TALAASH_PROJECT_DIR=%%~D
)
if defined TALAASH_PROJECT_DIR (
  echo Talaash project: %TALAASH_PROJECT_DIR%
) else (
  echo WARNING: Talaash project folder nahi mila.
  echo "project open karo" wali command tab hi chalegi jab App_Project
  echo is PC par ho. Baqi commands ^(Chrome, calculator, website^) chalengi.
)

rem ---- Android Studio khud dhoondo ----
set ANDROID_STUDIO_EXE=
for %%E in (
  "C:\Program Files\Android\Android Studio\bin\studio64.exe"
  "C:\Program Files (x86)\Android\Android Studio\bin\studio64.exe"
  "%LOCALAPPDATA%\Programs\Android Studio\bin\studio64.exe"
) do (
  if not defined ANDROID_STUDIO_EXE if exist "%%~E" set ANDROID_STUDIO_EXE=%%~E
)
if defined ANDROID_STUDIO_EXE (
  echo Android Studio: %ANDROID_STUDIO_EXE%
) else (
  echo WARNING: Android Studio nahi mila is PC par.
)
echo.

rem ---- Zaroori cheezein install karo (streamlit nahi chahiye) ----
echo Packages check ho rahe hain, pehli dafa 1-2 minute lag sakte hain...
%PYCMD% -m pip install --quiet requests pyautogui SpeechRecognition
if errorlevel 1 echo WARNING: kuch packages install nahi hue - agent phir bhi try karega.
%PYCMD% -m pip install --quiet PyAudio
if errorlevel 1 echo NOTE: PyAudio install nahi hua - mic nahi chalega, lekin type karke command chalegi.
echo.

rem ---- Pehle key + model test karo, phir agent ----
if exist "test_key.py" (
  %PYCMD% test_key.py
  if errorlevel 1 (
    echo.
    echo Test fail hua. Upar wala error screenshot bhej dein.
    echo Agar key ghalat paste hui thi to .openrouter_key.txt delete karke START dobara chalayen.
    pause
    exit /b 1
  )
  echo.
)

echo Agent chal raha hai. Command type karen, ya mic ke liye sirf Enter dabayen.
echo Pehli test command: Android Studio open karo
echo Band karne ke liye: exit
echo.
%PYCMD% agent.py
echo.
echo Agent band ho gaya.
pause
