' IRIS AI Assistant - Create Desktop Shortcut
' This script creates a desktop shortcut to launch IRIS with UI

Set oWS = WScript.CreateObject("WScript.Shell")
Set oFS = WScript.CreateObject("Scripting.FileSystemObject")

' Get the script's directory
sScriptDir = oFS.GetParentFolderName(WScript.ScriptFullName)

' Path to the batch file
sBatchPath = sScriptDir & "\launch_iris_ui.bat"

' Path to the desktop
sDesktopPath = oWS.SpecialFolders("Desktop")

' Shortcut name
sShortcutName = "IRIS AI Assistant.lnk"

' Create the shortcut
Set oShortcut = oWS.CreateShortcut(sDesktopPath & "\" & sShortcutName)
oShortcut.TargetPath = sBatchPath
oShortcut.WorkingDirectory = sScriptDir
oShortcut.Description = "Launch IRIS AI Assistant with UI"
oShortcut.Save

WScript.Echo "Desktop shortcut created successfully!"
