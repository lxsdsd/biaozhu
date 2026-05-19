import React from "react";
import { Spinner } from "../../../components";
import { useAPI } from "../../../providers/ApiProvider";
import { cn } from "../../../utils/bem";
import "./Config.styl";
import { useTranslation } from "react-i18next";

const listClass = cn("templates-list");
const SPEECH_TEMPLATE_GROUPS = new Set(["Audio/Speech Processing", "英语学习模型专用"]);
const HIDDEN_SPEECH_TEMPLATE_TITLES = new Set(["ASR 候选结果选择", "ASR Hypotheses Selection"]);
const PREFERRED_GROUP_ORDER = ["英语学习模型专用", "Audio/Speech Processing"];

const Arrow = () => (
  <svg width="8" height="12" viewBox="0 0 8 12" fill="none" xmlns="http://www.w3.org/2000/svg">
    <title>箭头图标</title>
    <path opacity="0.9" d="M2 10L6 6L2 2" stroke="currentColor" strokeWidth="2" strokeLinecap="square" />
  </svg>
);

const TemplatesInGroup = ({ templates, group, onSelectRecipe, templateTitleMap }) => {
  const picked = templates
    .filter((recipe) => recipe.group === group)
    // templates without `order` go to the end of the list
    .sort((a, b) => (a.order ?? Number.POSITIVE_INFINITY) - (b.order ?? Number.POSITIVE_INFINITY));

  return (
    <ul>
      {picked.map((recipe) => (
        <li key={recipe.title} onClick={() => onSelectRecipe(recipe)} className={listClass.elem("template")}>
          <img src={recipe.image} alt={""} />
          <h3>{templateTitleMap[recipe.title] || recipe.title}</h3>
        </li>
      ))}
    </ul>
  );
};

export const TemplatesList = ({ selectedGroup, selectedRecipe, onCustomTemplate, onSelectGroup, onSelectRecipe }) => {
  const { t } = useTranslation();
  const [groups, setGroups] = React.useState([]);
  const [templates, setTemplates] = React.useState();
  const api = useAPI();

  // 分类名称映射（中英文）
  const groupNameMap = {
    "英语学习模型专用": "英语学习模型专用",
    "Audio/Speech Processing": t("templates.audio_speech_processing"),
    "Computer Vision": t("templates.computer_vision"),
    "Natural Language Processing": t("templates.natural_language_processing"),
    "Conversational AI": t("templates.conversational_ai"),
    "Ranking & Scoring": t("templates.ranking_scoring"),
    "Structured Data Parsing": t("templates.structured_data_parsing"),
    "Time Series Analysis": t("templates.time_series_analysis"),
    "Videos": t("templates.videos"),
    "Generative AI": t("templates.generative_ai"),
  };

  // 音频模板标题映射（中英文）
  const templateTitleMap = {
    "Automatic Speech Recognition": t("templates.asr", "Automatic Speech Recognition"),
    "Automatic Speech Recognition using Segments": t(
      "templates.asr_segments",
      "Automatic Speech Recognition using Segments",
    ),
    "Conversational Analysis": t("templates.conversational_analysis", "Conversational Analysis"),
    "Intent Classification": t("templates.intent_classification", "Intent Classification"),
    "Signal Quality Detection": t("templates.signal_quality_detection", "Signal Quality Detection"),
    "Sound Event Detection": t("templates.sound_event_detection", "Sound Event Detection"),
    "Speaker Segmentation": t("templates.speaker_segmentation", "Speaker Segmentation"),
    "Speech Transcription": t("templates.speech_transcription", "Speech Transcription"),
  };


  React.useEffect(() => {
    const loadTemplates = async () => {
      const res = await api.callApi("configTemplates");

      if (!res) return;

      const speechTemplates = (res.templates ?? []).filter((template) => {
        return SPEECH_TEMPLATE_GROUPS.has(template.group) && !HIDDEN_SPEECH_TEMPLATE_TITLES.has(template.title);
      });

      const groups = [...new Set(speechTemplates.map((template) => template.group))].sort((a, b) => {
        const aIndex = PREFERRED_GROUP_ORDER.indexOf(a);
        const bIndex = PREFERRED_GROUP_ORDER.indexOf(b);
        const aRank = aIndex === -1 ? Number.POSITIVE_INFINITY : aIndex;
        const bRank = bIndex === -1 ? Number.POSITIVE_INFINITY : bIndex;

        if (aRank !== bRank) return aRank - bRank;
        return a.localeCompare(b);
      });

      setTemplates(speechTemplates);
      setGroups(groups);
    };

    loadTemplates();
  }, []);

  const selected = selectedGroup || groups[0];

  return (
    <div className={listClass}>
      <aside className={listClass.elem("sidebar")}>
        <ul>
          {groups.map((group) => (
            <li
              key={group}
              onClick={() => onSelectGroup(group)}
              className={listClass.elem("group").mod({
                active: selected === group,
                selected: selectedRecipe?.group === group,
              })}
            >
              {groupNameMap[group] || group}
              <Arrow />
            </li>
          ))}
        </ul>
        <button type="button" onClick={onCustomTemplate} className={listClass.elem("custom-template")}>
          {t("templates.custom_template")}
        </button>
      </aside>
      <main>
        {!templates && <Spinner style={{ width: "100%", height: 200 }} />}
        <TemplatesInGroup
          templates={templates || []}
          group={selected}
          onSelectRecipe={onSelectRecipe}
          templateTitleMap={templateTitleMap}
        />
      </main>
    </div>
  );
};
