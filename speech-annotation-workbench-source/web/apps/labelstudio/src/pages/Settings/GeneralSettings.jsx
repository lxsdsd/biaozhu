import React, { useCallback, useContext } from "react";
import i18n from "../../i18n";
import { Button } from "../../components";
import { Form, Input, Label, TextArea } from "../../components/Form";
import { RadioGroup } from "../../components/Form/Elements/RadioGroup/RadioGroup";
import { ProjectContext } from "../../providers/ProjectProvider";
import { Block, cn, Elem } from "../../utils/bem";
import { EnterpriseBadge } from "../../components/Badges/Enterprise";
import "./settings.styl";
import { FF_LSDV_E_297, isFF } from "../../utils/feature-flags";
import { useTranslation } from "react-i18next";

export const GeneralSettings = () => {
  const { t } = useTranslation();
  const { project, fetchProject } = useContext(ProjectContext);

  const updateProject = useCallback(() => {
    if (project.id) fetchProject(project.id, true);
  }, [project]);

  const colors = ["#FDFDFC", "#FF4C25", "#FF750F", "#ECB800", "#9AC422", "#34988D", "#617ADA", "#CC6FBE"];

  const samplings = [
    { 
      value: "Sequential", 
      label: t("settings.sequential_sampling"), 
      description: t("settings.sequential_sampling_desc")
    },
    { 
      value: "Uniform", 
      label: t("settings.random_sampling"), 
      description: t("settings.random_sampling_desc")
    },
  ];

  return (
    <Block name="general-settings">
      <Elem name={"wrapper"}>
        <h1>{t("settings.general_settings")}</h1>
        <Block name="settings-wrapper">
          <Form action="updateProject" formData={{ ...project }} params={{ pk: project.id }} onSubmit={updateProject}>
            <Form.Row columnCount={1} rowGap="16px">
              <Input name="title" label={t("settings.project_name")} />

              <TextArea name="description" label={t("settings.description")} style={{ minHeight: 128 }} />
              <RadioGroup name="color" label={t("settings.color")} size="large" labelProps={{ size: "large" }}>
                {colors.map((color) => (
                  <RadioGroup.Button key={color} value={color}>
                    <Block name="color" style={{ "--background": color }} />
                  </RadioGroup.Button>
                ))}
              </RadioGroup>

              <RadioGroup label={t("settings.task_sampling")} labelProps={{ size: "large" }} name="sampling" simple>
                {samplings.map(({ value, label, description }) => (
                  <RadioGroup.Button
                    key={value}
                    value={`${value} sampling`}
                    label={label}
                    description={description}
                  />
                ))}
                {isFF(FF_LSDV_E_297) && (
                  <RadioGroup.Button
                    key="uncertainty-sampling"
                    value=""
                    label={
                      <>
                        {t("settings.uncertainty_sampling")} <EnterpriseBadge />
                      </>
                    }
                    disabled
                    description={
                      <>
                        {t("settings.uncertainty_sampling_desc")}
                      </>
                    }
                  />
                )}
              </RadioGroup>
            </Form.Row>

            <Form.Actions>
              <Form.Indicator>
                <span case="success">{t("common.saved")}</span>
              </Form.Indicator>
              <Button type="submit" look="primary" style={{ width: 120 }}>
                {t("common.save")}
              </Button>
            </Form.Actions>
          </Form>
        </Block>
      </Elem>
    </Block>
  );
};

GeneralSettings.menuItem = i18n.t("menu.general", "通用");
GeneralSettings.path = "/";
GeneralSettings.exact = true;
