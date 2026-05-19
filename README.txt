交付目录说明

1. speech-annotation-workbench-source
   精简后的源码交付目录，包含当前源码与预构建镜像归档。

2. speech-annotation-workbench-launcher
   独立启动目录，内含 Windows EXE 与 Linux 启动二进制。

使用方式

1. 保持这两个目录并列放置。
2. Windows 运行 speech-annotation-workbench-launcher/SpeechAnnotationWorkbenchLauncher.exe
3. Linux 运行 speech-annotation-workbench-launcher/SpeechAnnotationWorkbenchLauncher

本版修正

1. 使用新的镜像版本标签，避免误用本机旧镜像。
2. source/images/workbench-images.tar 已包含本版镜像。
3. 创建项目页的 Enterprise/Heidi 外链提示隐藏规则已按实际 DOM 修正。
