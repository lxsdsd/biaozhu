import { formatDistanceToNow, format, parseISO } from "date-fns";
import { useCallback, useContext } from "react";
import { useTranslation } from "react-i18next";
import { LsEllipsis } from "../../../assets/icons";

import truncate from "truncate-middle";
import { Button, Dropdown, Menu } from "../../../components";
import { confirm } from "../../../components/Modal/Modal";
import { Oneof } from "../../../components/Oneof/Oneof";
import { Tooltip } from "../../../components/Tooltip/Tooltip";
import { ApiContext } from "../../../providers/ApiProvider";
import { Block, cn } from "../../../utils/bem";

import "./MachineLearningList.styl";

export const MachineLearningList = ({ backends, fetchBackends, onEdit, onTestRequest, onStartTraining }) => {
  const api = useContext(ApiContext);

  const onDeleteModel = useCallback(
    async (backend) => {
      await api.callApi("deleteMLBackend", {
        params: {
          pk: backend.id,
        },
      });
      await fetchBackends();
    },
    [fetchBackends, api],
  );

  return (
    <div>
      {backends.map((backend) => (
        <BackendCard
          key={backend.id}
          backend={backend}
          onStartTrain={onStartTraining}
          onDelete={onDeleteModel}
          onEdit={onEdit}
          onTestRequest={onTestRequest}
        />
      ))}
    </div>
  );
};

const BackendCard = ({ backend, onStartTrain, onEdit, onDelete, onTestRequest }) => {
  const { t } = useTranslation();

  const confirmDelete = useCallback(
    (backend) => {
      confirm({
        title: t("ml_list.delete_title"),
        body: t("ml_list.delete_confirm"),
        buttonLook: "destructive",
        onOk() {
          onDelete?.(backend);
        },
      });
    },
    [backend, onDelete, t],
  );

  const rootClass = cn("backend-card");

  return (
    <Block name="backend-card">
      <div className={rootClass.elem("title-container")}>
        <div>
          <BackendState backend={backend} />
          <div className={rootClass.elem("title")}>{backend.title}</div>
        </div>

        <div className={rootClass.elem("menu")}>
          <Dropdown.Trigger
            align="right"
            content={
              <Menu size="medium" contextual>
                <Menu.Item onClick={() => onEdit(backend)}>{t("ml_list.edit")}</Menu.Item>
                <Menu.Item onClick={() => onTestRequest(backend)}>{t("ml_list.send_test_request")}</Menu.Item>
                <Menu.Item onClick={() => onStartTrain(backend)}>{t("ml_list.start_training")}</Menu.Item>
                <Menu.Divider />
                <Menu.Item onClick={() => confirmDelete(backend)} isDangerous>
                  {t("ml_list.delete")}
                </Menu.Item>
              </Menu>
            }
          >
            <Button type="link" icon={<LsEllipsis />} style={{ padding: "15px" }} />
          </Dropdown.Trigger>
        </div>
      </div>

      <div className={rootClass.elem("meta")}>
        <div className={rootClass.elem("group")}>{truncate(backend.url, 20, 10, "...")}</div>
        <div className={rootClass.elem("group")}>
          <Tooltip title={format(parseISO(backend.created_at), "yyyy-MM-dd HH:mm:ss")}>
            <span>{t("ml_list.created")}&nbsp;{formatDistanceToNow(parseISO(backend.created_at), { addSuffix: true })}</span>
          </Tooltip>
        </div>
      </div>
    </Block>
  );
};

const BackendState = ({ backend }) => {
  const { t } = useTranslation();
  const { state } = backend;

  return (
    <div className={cn("ml").elem("status")}>
      <span className={cn("ml").elem("indicator").mod({ state })} />
      <Oneof value={state} className={cn("ml").elem("status-label")}>
        <span case="DI">{t("ml_list.state_disconnected")}</span>
        <span case="CO">{t("ml_list.state_connected")}</span>
        <span case="ER">{t("ml_list.state_error")}</span>
        <span case="TR">{t("ml_list.state_training")}</span>
        <span case="PR">{t("ml_list.state_predicting")}</span>
      </Oneof>
    </div>
  );
};
