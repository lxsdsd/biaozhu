@echo off
echo [1/4] 运行健康检查
powershell -ExecutionPolicy Bypass -File "%~dp0healthcheck-workbench.ps1"
echo [2/4] 运行样例训练测试
python -m unittest discover -s "%~dp0tests\delivery" -p "test_*.py"
echo [3/4] 导出默认项目
powershell -ExecutionPolicy Bypass -File "%~dp0export-workbench.ps1" -ProjectId 1 -OutputPath "%~dp0artifacts\exports\smoke-project-1.json"
echo [4/4] 生成样例适配包
powershell -ExecutionPolicy Bypass -File "%~dp0train-workbench.ps1" -ExportJson "%~dp0tests\delivery\fixtures\sample_export.json" -Version "smoke-delivery"
