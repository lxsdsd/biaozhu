import React from "react";
import i18n from "../../../i18n";
import { useTranslation } from "react-i18next";
import { Columns } from "../../../components/Columns/Columns";
import { Description } from "../../../components/Description/Description";
import { Block, cn } from "../../../utils/bem";
import { Elem } from "../../../utils/bem";
import { StorageSet } from "./StorageSet";
import "./StorageSettings.styl";
import { isInLicense, LF_CLOUD_STORAGE_FOR_MANAGERS } from "../../../utils/license-flags";

const isAllowCloudStorage = !isInLicense(LF_CLOUD_STORAGE_FOR_MANAGERS);

export const StorageSettings = () => {
  const { t } = useTranslation();
  const rootClass = cn("storage-settings");

  return isAllowCloudStorage ? (
    <Block name="storage-settings">
      <Elem name={"wrapper"}>
        <h1>{t("settings.storage_title")}</h1>
        <Description style={{ marginTop: 0 }}>
          {t("settings.storage_description")}
        </Description>

        <Columns count={2} gap="40px" size="320px" className={rootClass}>
          <StorageSet 
            title={t("settings.source_storage")} 
            buttonLabel={t("settings.add_source_storage")} 
            rootClass={rootClass} 
          />

          <StorageSet
            title={t("settings.target_storage")}
            target="export"
            buttonLabel={t("settings.add_target_storage")}
            rootClass={rootClass}
          />
        </Columns>
      </Elem>
    </Block>
  ) : null;
};

StorageSettings.title = i18n.t("settings.cloud_storage_title", "Cloud Storage");
StorageSettings.path = "/storage";
