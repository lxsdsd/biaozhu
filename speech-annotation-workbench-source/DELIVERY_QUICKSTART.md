# 交付快速验证

本文档面向新的 Windows 或 Linux 电脑，目标是在最短时间内把交付包跑起来并完成基本验收。

## 你会拿到什么

- 安装包目录 `speech-annotation-workbench/`
- Windows 启动器 `build/SpeechAnnotationWorkbenchLauncher.exe`
- Linux 启动器 `build/SpeechAnnotationWorkbenchLauncher`
- 模型归档 `models/asr_voice_recognition_new.tar`
- 可选镜像归档 `images/workbench-images.tar`

兼容说明：

- 历史模型文件名 `asr_voice_recognition_v2.tar` 仍可用

## 前提条件

- Windows：已安装并启动 Docker Desktop
- Linux：已安装 Docker Engine 与 Docker Compose Plugin

## 最短启动路径

1. 解压安装包
2. 复制 `.env.delivery.example` 为 `.env.delivery`
3. 确认模型 tar 位于 `models/` 目录
4. 如果有 `images/workbench-images.tar`，保留在 `images/` 目录
5. Windows 双击 `build/SpeechAnnotationWorkbenchLauncher.exe`
6. Linux 执行：

```bash
chmod +x build/SpeechAnnotationWorkbenchLauncher
./build/SpeechAnnotationWorkbenchLauncher
```

7. 浏览器访问 `http://127.0.0.1:8080/`
8. 使用默认管理员账号登录

默认管理员账号：

- 邮箱：`admin@localhost`
- 密码：`ChangeMe123!`

## 验收点

1. 首页可以正常打开
2. 默认项目已创建
3. ML backend 状态正常
4. 打开语音项目后可以看到预标注
5. 导入一条音频后可以触发识别

## 常见问题

### 缺少模型 tar

- 处理：把 `asr_voice_recognition_new.tar` 或 `asr_voice_recognition_v2.tar` 放入 `models/`

### 缺少镜像归档

- Windows：先运行 `bootstrap-workbench.bat`
- Linux：先运行 `./scripts/bootstrap.sh`

### 端口冲突

- 修改 `.env.delivery` 中的 `LABEL_STUDIO_PORT`

### Docker 未启动

- 先启动 Docker Desktop 或 Docker Engine，再重新运行启动器
