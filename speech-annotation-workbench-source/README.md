# 语音标注工具

`Speech Annotation Workbench` 是一个面向中文交付场景的语音标注与转写工具，基于 Apache 2.0 许可的 Label Studio 代码库进行本地化、模板收敛和交付整理。

本版本的目标不是继续作为通用 `Label Studio` 分发，而是作为独立交付的中文语音标注工具使用：

- 界面以中文为主，补齐语音标注链路上的关键交互文案。
- 创建项目时聚焦语音相关模板，保留语音转写、说话人分割、信号质量检测、声音事件检测、意图分类、对话分析、ASR 候选选择等能力。
- 保留原始开源许可证与来源说明，满足再分发时的合规要求。

## 官方能力理解

参考官方描述，Label Studio 的核心定位是一个支持音频、文本、图像、视频和时间序列等多类型数据的开源标注工具，支持可配置标注界面、导入导出以及机器学习集成。

本仓库当前交付范围聚焦在其中的语音/音频标注能力。

## 当前交付内容

- 中文化后的 Web 界面与主要交互。
- 语音相关模板与示例配置。
- 正式交付模板 1：`英语转写与说话人分段`
- 正式交付模板 2：`声音事件与情绪标注`
- 兼容模板：`英语学习语音标注（兼容模板）`
- 本地开发与运行所需的后端、前端和静态资源。
- 基于 Docker Compose 的本地一键交付入口，支持 Linux Shell 与 Windows 双击启动。
- 交付索引文档：[INDEX.md](./INDEX.md)
- 历史汉化记录：[汉化变更日志.md](./汉化变更日志.md)
- 汉化核查清单：[汉化检查清单.md](./汉化检查清单.md)
- 技术原理：[技术原理.md](./技术原理.md)
- 部署手册：[部署手册.md](./部署手册.md)
- 使用手册：[使用手册.md](./使用手册.md)
- 测试报告：[测试报告.md](./测试报告.md)
- 截图清单：[docs/screenshots/截图清单.md](./docs/screenshots/截图清单.md)
- 历史使用说明：[用户指南.md](./用户指南.md)

## 交付启动

### 推荐目录约定

1. 将模型归档放到仓库内的 `models/asr_voice_recognition_new.tar`，或者在 `.env.delivery` 中通过 `ASR_MODEL_TAR` 指向任意磁盘位置。
2. 历史文件名 `asr_voice_recognition_v2.tar` 仍兼容。
3. 从 `.env.delivery.example` 复制一份为 `.env.delivery`，按需修改端口、模型路径和默认项目参数。
4. 整个仓库可直接放在 Windows 或 Linux 任意目录，不再依赖固定的 `/mnt/d/...` 或 `/home/...` 路径。

### Linux

```bash
cp .env.delivery.example .env.delivery
./scripts/bootstrap.sh   # only if you do not have bundled images
./scripts/start.sh
```

停止服务：

```bash
./scripts/stop.sh
```

健康检查：

```bash
./scripts/healthcheck.sh
```

### Windows

1. 将 `.env.delivery.example` 复制为 `.env.delivery`
2. 如果发布包里已经带有 `images/workbench-images.tar`，直接双击 `start-workbench.bat`
3. 如果没有 bundled images，再先执行 `bootstrap-workbench.bat`
4. 初始化完成后双击 `start-workbench.bat`
5. 停止服务时双击 `stop-workbench.bat`
6. 检查运行状态时双击 `healthcheck-workbench.bat`
7. 需要清空运行数据时双击 `reset-workbench.bat`

当前 Windows 交付依赖 Docker Desktop。

- `bootstrap-workbench.bat` 用于首次初始化，会导入 3.3GB 模型并构建 Docker 镜像，耗时较长。
- `start-workbench.bat` 用于日常启动，只拉起现有容器并在可用后打开浏览器。
- 如果交付包里包含 `images/workbench-images.tar`，`start-workbench.bat` 会在缺镜像时自动导入，实现新机器上的一键启动。
- 如果希望把入口再收敛一点，可以双击 `start-workbench.vbs`。
- 如果在 Windows 开发机上安装了 Node.js，也可以执行 `build-windows-launcher.ps1` 生成 `build/SpeechAnnotationWorkbenchLauncher.exe`。

默认本地管理员账号：

- 邮箱：`admin@localhost`
- 密码：`ChangeMe123!`

## 发布打包

生成一个适合上传到网盘、IM 或 GitHub Release 的发布压缩包：

```bash
./scripts/package_release.sh
```

如果希望生成适合客户机一键启动的交付包，推荐同时打入预构建镜像：

```bash
./scripts/package_release.sh --with-images
```

如果希望生成包含模型 tar 的离线完整包：

```bash
./scripts/package_release.sh --with-images --with-model
```

快速验收说明见：[DELIVERY_QUICKSTART.md](./DELIVERY_QUICKSTART.md)

## 标注与训练

- Linux 导出项目：`./scripts/export_project.sh --project-id 1`
- Linux 生成训练/适配产物：`./scripts/train.sh --project-id 1`
- Linux 评测：`./scripts/evaluate.sh --manifest <manifest.jsonl>`
- Linux 冒烟检查：`./scripts/smoke_delivery.sh`
- Linux 真实样本冒烟：`./scripts/smoke_real_samples.sh --sample-dir <DIR> --count 5`
- Linux 真实样本并发压测：`./scripts/load_test_real_samples.sh --sample-dir <DIR> --requests 20 --concurrency 4`
- Linux 真实样本耐久压测：`./scripts/endurance_real_samples.sh --sample-dir <DIR> --duration-seconds 300 --concurrency 2`
- Linux 批量导入回归：`./scripts/import_real_samples_project.sh --sample-dir <DIR> --project-id 1 --count 100 --clear-project`
- Windows 导出项目：双击 `export-workbench.bat`
- Windows 生成训练/适配产物：双击 `train-workbench.bat`
- Windows 评测：双击 `evaluate-workbench.bat`
- Windows 冒烟检查：双击 `smoke-delivery.bat`
- Windows 真实样本冒烟：双击 `smoke-real-samples.bat -SampleDir <DIR>`
- Windows 真实样本并发压测：双击 `load-test-real-samples.bat -SampleDir <DIR>`
- Windows 真实样本耐久压测：双击 `endurance-real-samples.bat -SampleDir <DIR> -DurationSeconds 300 -Concurrency 2`
- Windows 批量导入回归：双击 `import-real-samples-project.bat -SampleDir <DIR> -ProjectId 1 -Count 100 -ClearProject`
- 训练产物默认输出到 `artifacts/datasets/<version>/` 和 `artifacts/models/<version>/`
- 当前交付版的模型优化方式为“基于已标注语料生成热词适配包 + 保留完整训练数据清单”，用于快速稳定地改进领域词识别，并为后续权重微调留好数据基线
- 交付版 `ml-backend` 镜像会在构建时预拉默认 ASR / VAD / PUNC 权重，减少客户机首次启动时的联网依赖
- 批量导入回归脚本使用临时 HTTP 文件服务，适合测试，不作为长期生产数据导入方式
- 耐久压测报告默认输出到 `artifacts/endurance/`，包含分钟级时延汇总、容器健康状态和重启次数增量

## 开发启动

### 后端

```bash
cd <repo-root>
source venv/bin/activate
python label_studio/manage.py migrate
python label_studio/manage.py runserver 0.0.0.0:8080
```

### 前端构建

```bash
cd <repo-root>/web
npx nx run editor:build:development
npx nx run labelstudio:build:development
```

## 仓库命名与分发原则

- 仓库英文名建议使用 `speech-annotation-workbench`
- 对外中文名使用 `语音标注工具`
- 保留 Apache 2.0 许可证、NOTICE 和上游来源说明
- 不再以 `label-studio` 作为新的产品名对外交付
- 交付优先级为“可复现的一键启动包”，而不是将整套多容器系统强行压成单一原生可执行文件
- 推荐交付形态为“源码 + 文档 + 预构建 Docker 镜像归档”，客户机通过 `start-workbench` 自动导入镜像后启动

## 上游来源

本项目基于 Label Studio 开源代码库进行二次开发与本地化：

- 上游仓库：https://github.com/HumanSignal/label-studio
- 官方站点：https://labelstud.io/
- 开源许可证：Apache License 2.0
