Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

repoRoot = fso.GetParentFolderName(WScript.ScriptFullName)
scriptPath = repoRoot & "\start-workbench.ps1"

If Not fso.FileExists(scriptPath) Then
  MsgBox "未找到 start-workbench.ps1，请确认当前文件位于 speech-annotation-workbench 根目录。", 16, "语音标注工具"
  WScript.Quit 1
End If

command = "powershell -NoProfile -ExecutionPolicy Bypass -File """ & scriptPath & """"
shell.Run command, 1, False
