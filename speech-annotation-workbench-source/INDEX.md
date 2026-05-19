# Index

## 仓库定位

本仓库用于交付中文化的 `语音标注工具 / Speech Annotation Workbench`，重点服务于语音转写、音频分段和语音质量相关标注场景。

## 核心目录

- `label_studio/`
  后端 Django 应用、模板配置、接口和静态资源入口。
- `label_studio/annotation_templates/`
  内置模板；当前交付重点保留语音相关模板。
- `label_studio/annotation_templates/audio-speech-processing/english-transcription-speaker-segmentation/`
  正式交付模板，面向说话人分段和逐片段英语转写。
- `label_studio/annotation_templates/audio-speech-processing/audio-event-emotion-annotation/`
  正式交付模板，面向事件分段和整体情绪分类。
- `label_studio/annotation_templates/audio-speech-processing/english-study-asr/`
  兼容旧项目的混合模板，保留但不再作为默认交付模板。
- `web/apps/labelstudio/`
  主前端应用。
- `web/libs/editor/`
  标注编辑器核心库，很多界面中文化在这里完成。
- `label_studio/core/static_build/`
  Django 侧使用的静态构建产物。
- `images/`
  项目图示与历史图片资源。
- `deploy/`
  Docker、Nginx、启动脚本等部署资源。
- `tools/label-studio-asr-backend/`
  Label Studio ML backend，负责把语音任务转发给本地 ASR 模型。
- `scripts/`
  交付脚本；包含模型镜像导入和整栈重建入口。
- `artifacts/`
  导出、训练适配、评测和真实样本冒烟报告的输出目录。

## 重要文档

- `README.md`
  项目概览、命名原则、启动方式。
- `DELIVERY_INDEX.md`
  当前交付目录索引，后续技术文档、部署文档、使用文档以此为纲。
- `用户指南.md`
  面向使用者的中文操作说明。
- `技术原理.md` / `部署手册.md` / `使用手册.md` / `测试报告.md`
  面向交付阶段的正式文档。
- `docs/screenshots/截图清单.md`
  交付文档配图清单与截图文件命名建议。
- `artifacts/smoke/real-sample-smoke-*.json`
  真实样本冒烟结果，可直接用于测试报告补充和问题复现。
- `artifacts/load-tests/real-sample-load-test-*.json`
  真实样本并发压测结果，可用于稳定性测试记录。
- `artifacts/endurance/real-sample-endurance-*.json`
  真实样本耐久压测结果，记录分钟级汇总、容器健康和重启次数变化。
- `artifacts/imports/real-sample-import-*.json`
  真实样本批量导入回归结果，用于批量任务测试。
- `汉化变更日志.md`
  记录多轮中文化修改。
- `汉化检查清单.md`
  记录已完成和待检查项。

## 当前重点能力

- 语音转写
- 自动语音识别
- 基于片段的自动语音识别
- 说话人分割
- 信号质量检测
- 声音事件检测
- 意图分类
- 对话分析
- ASR 候选结果选择
- 本地 ML backend 对接
- 离线模型镜像导入
- 真实样本预测冒烟
- 真实样本并发压测
- 真实样本耐久压测
- 批量导入回归

## 交付清理原则

- 删除 `.backup`、`*:Zone.Identifier` 等非源码文件。
- 保留许可证、NOTICE 和上游来源说明。
- 仓库对外名称不再使用 `Label Studio`，但内部兼容命令和模块名可按需保留。
- 本地模型镜像归档文件推荐命名为 `asr_voice_recognition_new.tar`，不直接入仓。
