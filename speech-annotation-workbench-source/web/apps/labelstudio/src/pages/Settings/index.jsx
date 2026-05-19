import React from "react";
import { useTranslation } from "react-i18next";
import { SidebarMenu } from "../../components/SidebarMenu/SidebarMenu";
import { WebhookPage } from "../WebhookPage/WebhookPage";
import { DangerZone } from "./DangerZone";
import { GeneralSettings } from "./GeneralSettings";
import { AnnotationSettings } from "./AnnotationSettings";
import { LabelingSettings } from "./LabelingSettings";
import { MachineLearningSettings } from "./MachineLearningSettings/MachineLearningSettings";
import { PredictionsSettings } from "./PredictionsSettings/PredictionsSettings";
import { StorageSettings } from "./StorageSettings/StorageSettings";
import { isInLicense, LF_CLOUD_STORAGE_FOR_MANAGERS } from "../../utils/license-flags";

const isAllowCloudStorage = !isInLicense(LF_CLOUD_STORAGE_FOR_MANAGERS);

export const MenuLayout = ({ children, ...routeProps }) => {
  const { t } = useTranslation();

  // 为每个菜单项添加翻译后的标题
  const translatedMenuItems = [
    { ...GeneralSettings, menuItem: t("menu.general") },
    { ...LabelingSettings, title: t("menu.labeling_interface") },
    { ...AnnotationSettings, title: t("menu.annotation") },
    { ...MachineLearningSettings, title: t("menu.model") },
    { ...PredictionsSettings, title: t("menu.predictions") },
    isAllowCloudStorage && { ...StorageSettings, title: t("menu.cloud_storage") },
    { ...WebhookPage, title: t("menu.webhooks") },
    { ...DangerZone, title: t("menu.danger_zone") },
  ].filter(Boolean);

  return (
    <SidebarMenu
      menuItems={translatedMenuItems}
      path={routeProps.match.url}
      children={children}
    />
  );
};

const pages = {
  AnnotationSettings,
  LabelingSettings,
  MachineLearningSettings,
  PredictionsSettings,
  WebhookPage,
  DangerZone,
};

isAllowCloudStorage && (pages.StorageSettings = StorageSettings);

export const SettingsPage = {
  title: "设置",
  path: "/settings",
  exact: true,
  layout: MenuLayout,
  component: GeneralSettings,
  pages,
};
