# Label Studio ASR Backend

本目录提供面向 `Speech Annotation Workbench` 的本地 ASR 后端。

## 作用

- 实现 Label Studio 兼容的 `/health`、`/setup`、`/validate`、`/predict`、`/versions` 接口
- 从 Label Studio 拉取音频任务
- 调用本地 `asr-module:latest` 镜像内的 FunASR / SenseVoice 风格模型
- 把转写文本、情绪标签、音频事件回写成预测结果
- 读取 `artifacts/models/current/` 下的适配包，并把热词与版本号注入预测链路

## 前提

- 先执行 `scripts/load_model_image.sh`
- 确保 `asr_voice_recognition_new.tar` 可访问
  - 推荐位置：`./models/asr_voice_recognition_new.tar`
  - 兼容旧文件名：`./models/asr_voice_recognition_v2.tar`
  - 或在 `.env.delivery` 中设置 `ASR_MODEL_TAR`

## 默认模型参数

- `ASR_MODEL_ID=iic/SenseVoiceSmall`
- `ASR_VAD_MODEL=fsmn-vad`
- `ASR_PUNC_MODEL=ct-punc`
- `ASR_DEVICE=cpu`
- `ASR_ADAPTATION_DIR=/opt/workbench-models/current`

## 交付说明

- 交付镜像构建阶段会预拉默认 ASR / VAD / PUNC 权重，避免客户机首次启动时再联网下载
- 如需切换模型底座，应在构建镜像前同步调整 `ASR_MODEL_ID`、`ASR_VAD_MODEL`、`ASR_PUNC_MODEL`
