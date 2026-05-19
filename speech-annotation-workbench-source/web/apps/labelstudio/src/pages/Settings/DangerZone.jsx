import { useMemo, useState } from "react";
import i18n from "../../i18n";
import { useHistory } from "react-router";
import { useTranslation } from "react-i18next";
import { Button } from "../../components";
import { Label } from "../../components/Form";
import { confirm } from "../../components/Modal/Modal";
import { Spinner } from "../../components/Spinner/Spinner";
import { useAPI } from "../../providers/ApiProvider";
import { useProject } from "../../providers/ProjectProvider";
import { cn } from "../../utils/bem";

export const DangerZone = () => {
  const { t } = useTranslation();
  const { project } = useProject();
  const api = useAPI();
  const history = useHistory();
  const [processing, setProcessing] = useState(null);

  const handleOnClick = (type) => () => {
    confirm({
      title: t("settings.action_confirmation"),
      body: t("settings.delete_all_warning"),
      okText: t("settings.proceed"),
      buttonLook: "destructive",
      onOk: async () => {
        setProcessing(type);
        if (type === "annotations") {
          // console.log('delete annotations');
        } else if (type === "tasks") {
          // console.log('delete tasks');
        } else if (type === "predictions") {
          // console.log('delete predictions');
        } else if (type === "reset_cache") {
          await api.callApi("projectResetCache", {
            params: {
              pk: project.id,
            },
          });
        } else if (type === "tabs") {
          await api.callApi("deleteTabs", {
            body: {
              project: project.id,
            },
          });
        } else if (type === "project") {
          await api.callApi("deleteProject", {
            params: {
              pk: project.id,
            },
          });
          history.replace("/projects");
        }
        setProcessing(null);
      },
    });
  };

  const buttons = useMemo(
    () => [
      {
        type: "annotations",
        disabled: true,
        label: `${t("settings.delete_annotations")} (${project.total_annotations_number})`,
      },
      {
        type: "tasks",
        disabled: true,
        label: `${t("settings.delete_tasks")} (${project.task_number})`,
      },
      {
        type: "predictions",
        disabled: true,
        label: `${t("settings.delete_predictions")} (${project.total_predictions_number})`,
      },
      {
        type: "reset_cache",
        help: t("settings.reset_cache_help"),
        label: t("settings.reset_cache"),
      },
      {
        type: "tabs",
        help: t("settings.delete_tabs_help"),
        label: t("settings.delete_tabs"),
      },
      {
        type: "project",
        help: t("settings.delete_project_help"),
        label: t("settings.delete_project"),
      },
    ],
    [project, t],
  );

  return (
    <div className={cn("simple-settings")}>
      <h1>{t("settings.danger_zone")}</h1>
      <Label description={t("settings.danger_zone_desc")} />

      {project.id ? (
        <div style={{ marginTop: 16 }}>
          {buttons.map((btn) => {
            const waiting = processing === btn.type;
            const disabled = btn.disabled || (processing && !waiting);

            return (
              btn.disabled !== true && (
                <div className={cn("settings-wrapper")} key={btn.type}>
                  <h3>{btn.label}</h3>
                  {btn.help && <Label description={btn.help} style={{ width: 600, display: "block" }} />}
                  <Button
                    look="danger"
                    disabled={disabled}
                    waiting={waiting}
                    onClick={handleOnClick(btn.type)}
                    style={{ marginTop: 16 }}
                  >
                    {btn.label}
                  </Button>
                </div>
              )
            );
          })}
        </div>
      ) : (
        <div style={{ display: "flex", justifyContent: "center", marginTop: 32 }}>
          <Spinner size={32} />
        </div>
      )}
    </div>
  );
};

DangerZone.title = i18n.t("settings.danger_zone_title", "Danger Zone");
DangerZone.path = "/danger-zone";
