import React, { useEffect, useRef, useState } from "react";
import { useHistory } from "react-router";
import { useTranslation } from "react-i18next";
import { Button } from "../../components";
import { Form, Input } from "../../components/Form";
import { Modal } from "../../components/Modal/Modal";
import { Space } from "../../components/Space/Space";
import { useAPI } from "../../providers/ApiProvider";
import { useFixedLocation, useParams } from "../../providers/RoutesProvider";
import { BemWithSpecifiContext } from "../../utils/bem";
import { isDefined } from "../../utils/helpers";
import "./ExportPage.styl";

const EXPORT_FORMAT_I18N = {
  JSON: {
    title: "JSON",
    description: "将原始 JSON 数据导出为单个 JSON 文件，包含数据与标注（通用标注交换格式）。",
  },
  JSONMIN: {
    title: "JSON-MIN",
    description: '仅导出原始 JSON 中的 "from_name"、"to_name" 字段对应结果，适合只导出标注。',
  },
  CSV: {
    title: "CSV",
    description: '结果以逗号分隔格式导出，列名由 "from_name" 和 "to_name" 字段指定。',
  },
  TSV: {
    title: "TSV",
    description: '结果以制表符分隔格式导出，列名由 "from_name" 和 "to_name" 字段指定。',
  },
  YOLOV8OBB: {
    title: "YOLOv8 OBB",
    description:
      "每张图片生成一个 TXT 文件，使用四个角点（0~1 归一化坐标）表示旋转框，适合导出旋转目标。",
  },
  ASRMANIFEST: {
    title: "ASR Manifest",
    description: "导出自动语音识别转写标注，格式兼容 NVIDIA NeMo 所需 JSON manifest。",
  },
  CONLL2003: {
    title: "CONLL2003",
    description: "用于 CoNLL-2003 命名实体识别挑战的常见格式。",
  },
  COCO: {
    title: "COCO",
    description: "COCO 常用格式，适用于目标检测与图像分割（多边形、矩形）任务。",
  },
  PASCALVOCXML: {
    title: "Pascal VOC XML",
    description: "常见 XML 格式，适用于目标检测与多边形图像分割任务。",
  },
  YOLO: {
    title: "YOLO",
    description: "每张图片生成一个 TXT 文件，包含类别、坐标、高宽等标注信息。",
  },
};

const EXPORT_TAG_I18N = {
  "speech recognition": "语音识别",
  "image segmentation": "图像分割",
  "object detection": "目标检测",
  "sequence labeling": "序列标注",
  "text tagging": "文本标注",
  "named entity recognition": "命名实体识别",
};

const normalizeFormatName = (name = "") => String(name).replace(/[\s\-_]/g, "").toUpperCase();

const localizeFormat = (format) => {
  const key = normalizeFormatName(format?.name || format?.title);
  const mapped = EXPORT_FORMAT_I18N[key] ?? {};
  const tags = Array.isArray(format?.tags) ? format.tags.map((tag) => EXPORT_TAG_I18N[tag] ?? tag) : format?.tags;

  return {
    ...format,
    title: mapped.title ?? format.title,
    description: mapped.description ?? format.description,
    tags,
  };
};

// const formats = {
//   json: 'JSON',
//   csv: 'CSV',
// };

const downloadFile = (blob, filename) => {
  const link = document.createElement("a");

  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
};

const { Block, Elem } = BemWithSpecifiContext();

const wait = () => new Promise((resolve) => setTimeout(resolve, 5000));

export const ExportPage = () => {
  const { t } = useTranslation();
  const history = useHistory();
  const location = useFixedLocation();
  const pageParams = useParams();
  const api = useAPI();

  const [previousExports, setPreviousExports] = useState([]);
  const [downloading, setDownloading] = useState(false);
  const [downloadingMessage, setDownloadingMessage] = useState(false);
  const [availableFormats, setAvailableFormats] = useState([]);
  const [currentFormat, setCurrentFormat] = useState("JSON");

  /** @type {import('react').RefObject<Form>} */
  const form = useRef();

  const proceedExport = async () => {
    setDownloading(true);

    const message = setTimeout(() => {
      setDownloadingMessage(true);
    }, 1000);

    const params = form.current.assembleFormData({
      asJSON: true,
      full: true,
      booleansAsNumbers: true,
    });

    const response = await api.callApi("exportRaw", {
      params: {
        pk: pageParams.id,
        ...params,
      },
    });

    if (response.ok) {
      const blob = await response.blob();

      downloadFile(blob, response.headers.get("filename"));
    } else {
      api.handleError(response);
    }

    setDownloading(false);
    setDownloadingMessage(false);
    clearTimeout(message);
  };

  useEffect(() => {
    if (isDefined(pageParams.id)) {
      api
        .callApi("previousExports", {
          params: {
            pk: pageParams.id,
          },
        })
        .then(({ export_files }) => {
          setPreviousExports(export_files.slice(0, 1));
        });

      api
        .callApi("exportFormats", {
          params: {
            pk: pageParams.id,
          },
        })
        .then((formats) => {
          setAvailableFormats(formats);
          setCurrentFormat(formats[0]?.name);
        });
    }
  }, [pageParams]);

  // const formatSelect = (
  //   <Label text="Export format" style={{display: "block", width: "mix-content"}} flat>
  //     <Dropdown.Trigger content={(
  //       <Menu size="medium">
  //         {Object.entries(formats).map(([key, value]) => {
  //           return <Menu.Item key={key} onClick={() => setFormat(key)}>{value}</Menu.Item>;
  //         })}
  //       </Menu>
  //     )}>
  //       <Button size="small" style={{textAlign: "left"}}>
  //         <span>{formats[format]}</span>
  //       </Button>
  //     </Dropdown.Trigger>
  //   </Label>
  // );

  // const aggregation = (
  //   <Form.Row columnCount={2}>
  //     {/* TODO: We don't have api for different formats yet, so let's hide the select for now */}
  //     {/* {formatSelect} */}

  //     <RadioGroup label="Aggregation of annotations" size="small" name="aggregator_type" labelProps={{size: "large", flat: true}}>
  //       <RadioGroup.Button value="majority_vote" checked>
  //         Majority vote
  //       </RadioGroup.Button>
  //       <RadioGroup.Button value="no_aggregation">
  //         No aggregation
  //       </RadioGroup.Button>
  //     </RadioGroup>
  //   </Form.Row>
  // );

  // const exportHistory = (
  //   <Label text="Previous exports" size="large" flat>
  //     {previousExports.map(file => {
  //       const basename = file.url.split('/').reverse()[0];
  //       return (
  //         <Button key={file.url} href={file.url} size="medium" download={basename} icon={<FaFileDownload/>}>
  //           {basename}
  //         </Button>
  //       );
  //     })}
  //   </Label>
  // );

  return (
    <Modal
      onHide={() => {
        const path = location.pathname.replace(ExportPage.path, "");
        const search = location.search;

        history.replace(`${path}${search !== "?" ? search : ""}`);
      }}
      title={t("export.title")}
      style={{ width: 720 }}
      closeOnClickOutside={false}
      allowClose={!downloading}
      // footer="Read more about supported export formats in the Documentation."
      visible
    >
      <Block name="export-page">
        <FormatInfo
          availableFormats={availableFormats}
          selected={currentFormat}
          onClick={(format) => setCurrentFormat(format.name)}
        />

        <Form ref={form}>
          <Input type="hidden" name="exportType" value={currentFormat} />

          {/* {aggregation} */}

          {/*<Form.Row columnCount={3} style={{marginTop: 24}}>*/}
          {/*  <Toggle label="Only finished tasks" name="finished" checked/>*/}
          {/*  <Toggle label="Include full task descriptions" name="return_task" checked/>*/}
          {/*  <Toggle label="Include predictions" name="return_predictions" checked/>*/}
          {/*</Form.Row>*/}
        </Form>

        <Elem name="footer">
          <Space style={{ width: "100%" }} spread>
            <Elem name="recent">{/* {exportHistory} */}</Elem>
            <Elem name="actions">
              <Space>
                {downloadingMessage && t("export.preparing")}
                <Elem tag={Button} name="finish" look="primary" onClick={proceedExport} waiting={downloading}>
                  {t("export.export_button")}
                </Elem>
              </Space>
            </Elem>
          </Space>
        </Elem>
      </Block>
    </Modal>
  );
};

const FormatInfo = ({ availableFormats, selected, onClick }) => {
  const { t } = useTranslation();
  const localizedFormats = availableFormats.map(localizeFormat);

  return (
    <Block name="formats">
      <Elem name="info">{t("export.format_info")}</Elem>
      <Elem name="list">
        {localizedFormats.map((format) => (
          <Elem
            key={format.name}
            name="item"
            mod={{
              active: !format.disabled,
              selected: format.name === selected,
            }}
            onClick={!format.disabled ? () => onClick(format) : null}
          >
            <Elem name="name">
              {format.title}

              <Space size="small">
                {format.tags?.map?.((tag, index) => (
                  <Elem key={index} name="tag">
                    {tag}
                  </Elem>
                ))}
              </Space>
            </Elem>

            {format.description && <Elem name="description">{format.description}</Elem>}
          </Elem>
        ))}
      </Elem>
      <Elem name="feedback">
        {t("export.no_format_found")}
        <br />
        <a className="no-go" href="https://slack.labelstud.io/?source=product-export" target="_blank" rel="noreferrer">
          {t("export.contact_slack")}
        </a>{" "}
        <a
          className="no-go"
          href="https://github.com/heartexlabs/label-studio-converter/issues"
          target="_blank"
          rel="noreferrer"
        >
          {t("export.submit_issue")}
        </a>
      </Elem>
    </Block>
  );
};

ExportPage.path = "/export";
ExportPage.modal = true;
