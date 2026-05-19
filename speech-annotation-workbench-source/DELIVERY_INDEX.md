# 交付目录索引

本文档用于后续技术文档、部署文档、使用文档的目录基线说明。

## 交付根目录

- 源码基线目录：仓库根目录 `speech-annotation-workbench/`
- 推荐模型镜像归档：`speech-annotation-workbench/models/asr_voice_recognition_new.tar`
- 可选覆盖方式：在 `.env.delivery` 中设置 `ASR_MODEL_TAR=/absolute/path/to/asr_voice_recognition_new.tar`
- 兼容旧文件名：`asr_voice_recognition_v2.tar`

## 目录职责

- `Dockerfile`
  交付镜像构建文件。当前直接使用仓库内提交的 `web/dist` 前端产物，避免 Docker 构建依赖独立 `.git`。
- `docker-compose.yml`
  交付编排入口，包含 `nginx`、`app`、`db`、`ml-backend` 四个服务。
- `.env.delivery.example`
  非敏感交付配置模板，用于统一端口、模型路径、默认项目和模型参数。
- `label_studio/`
  主应用源码目录，包含 Django 后端、模板、静态资源和业务逻辑。
- `label_studio/core/bootstrap.py`
  本地单机交付模式的自动引导逻辑，会自动恢复管理员、默认项目、示例音频和 ML backend 连接。
- `label_studio/core/middleware.py`
  接入本地交付模式中间件，确保首次访问即可自动完成初始化。
- `label_studio/annotation_templates/audio-speech-processing/english-transcription-speaker-segmentation/`
  正式交付模板，支持片段切分、说话人标签和逐片段英文转写。
- `label_studio/annotation_templates/audio-speech-processing/audio-event-emotion-annotation/`
  正式交付模板，支持声音事件片段标注和整体情绪分类。
- `label_studio/annotation_templates/audio-speech-processing/english-study-asr/`
  兼容旧项目的混合模板，保留联合标注能力。
- `tools/label-studio-asr-backend/`
  Label Studio ML backend 兼容层，负责请求格式转换、预测结果回写，以及读取 `artifacts/models/current/` 下的适配包。
- `artifacts/datasets/`
  训练数据中间产物目录，保存导出的任务、片段、事件和 ASR manifest。
- `artifacts/models/`
  版本化模型适配包目录，`current/` 为当前启用版本。
- `scripts/common.sh`
  Shell 交付脚本的共享配置入口，统一加载 `.env.delivery`、计算仓库根目录、解析模型 tar 和 Compose 参数。
- `scripts/load_model_image.sh`
  优先从 `ASR_MODEL_TAR`、`./models/asr_voice_recognition_new.tar`、兼容旧文件名、仓库同级 tar 自动发现模型归档并导入为 `asr-module:latest`。
- `scripts/export_project.sh`
  从当前运行中的 Label Studio 导出项目 JSON，供后续训练/适配使用。
- `scripts/train.sh`
  从项目导出或现有 JSON 生成训练数据清单与适配包，并重启 `ml-backend` 使新版本生效。
- `scripts/rebuild_delivery_stack.sh`
  一键导入模型镜像，先用普通 `docker build` 构建主应用和 ML backend 镜像，再按 `docker-compose.yml` 中声明的项目名重建 Docker Compose 交付栈；如需额外清理历史项目，可通过 `LEGACY_COMPOSE_PROJECTS` 在运行时传入。
- `scripts/verify_runtime_chain.sh`
  在实际重建前检查 Docker CLI、模型归档、基础镜像和 Compose 配置链路，尽早暴露 daemon 或路径问题。
- `scripts/start.sh` / `scripts/stop.sh` / `scripts/healthcheck.sh` / `scripts/reset.sh`
  Linux 下的一键交付脚本，覆盖启动、停止、巡检和数据重置。
- `start-workbench.bat` / `stop-workbench.bat` / `healthcheck-workbench.bat` / `reset-workbench.bat`
  Windows 双击入口，调用 PowerShell 交付脚本，面向非命令行使用者。
- `var/label-studio-data/`
  运行期数据目录，存放 Label Studio 数据文件、上传文件和运行状态；`scripts/rebuild_delivery_stack.sh` 会在启动前自动补齐写权限；不纳入源码版本管理。

## 运行链路

1. 将 `.env.delivery.example` 复制为 `.env.delivery`，按需设置端口、模型路径、默认账号和项目标题。
2. 执行 Linux `scripts/start.sh` 或 Windows `start-workbench.bat`。
3. 启动脚本内部会导入模型镜像、验证 Docker 与 Compose 链路，并重建整套服务。
4. `docker-compose.yml` 启动 `ml-backend`，其基础镜像为 `asr-module:latest`。
5. `app` 首次访问时通过 `bootstrap.py` 自动创建默认中文项目，并连接 `ml-backend`。
6. 默认项目内使用 `english-transcription-speaker-segmentation` 模板进行预测式语音标注。
7. 如需事件与情绪标注，可新建项目并选择 `audio-event-emotion-annotation` 模板。
8. 训练/适配脚本产物写入 `artifacts/models/current/`，`ml-backend` 会在重启后自动读取。

## 后续文档建议拆分

- 技术文档：重点解释 `bootstrap.py`、`docker-compose.yml`、`tools/label-studio-asr-backend/`
- 部署文档：重点解释 `.env.delivery`、模型 tar 导入、Compose 启动、端口和数据目录
- 使用文档：重点解释模板选择、导入音频、触发预测、人工校对
