@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "DGN_JAVAC=javac"
set "DGN_JAVA=java"
if defined JAVA_HOME if exist "%JAVA_HOME%\bin\javac.exe" (
    set "DGN_JAVAC=%JAVA_HOME%\bin\javac.exe"
    set "DGN_JAVA=%JAVA_HOME%\bin\java.exe"
)
if not exist "build\classes\" mkdir "build\classes"
"%DGN_JAVAC%" --release 17 -encoding UTF-8 -cp "lib\*" -sourcepath "src" -d "build\classes" "src\dgnjava\MarketPanel.java"
if errorlevel 1 goto failed
"%DGN_JAVA%" --enable-native-access=ALL-UNNAMED -cp "build\classes;lib\*" dgnjava.MarketPanel %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Please check the message above. JDK 17 or later is required.
pause
exit /b 1
