import { forwardRef, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "../../../components";
import { InlineError } from "../../../components/Error/InlineError";
import { Form, Input } from "../../../components/Form";
import { Oneof } from "../../../components/Oneof/Oneof";
import { ApiContext } from "../../../providers/ApiProvider";
import { Block, Elem } from "../../../utils/bem";
import { isDefined } from "../../../utils/helpers";

export const StorageForm = forwardRef(({ onSubmit, target, project, rootClass, storage, storageTypes }, ref) => {
  /**@type {import('react').RefObject<Form>} */
  const { t } = useTranslation();
  const api = useContext(ApiContext);
  const formRef = ref ?? useRef();
  const [type, setType] = useState(storage?.type ?? storageTypes?.[0]?.name ?? "s3");
  const [checking, setChecking] = useState(false);
  const [connectionValid, setConnectionValid] = useState(null);
  const [formFields, setFormFields] = useState([]);


  // 存储表单字段标签翻译映射
  const storageFieldLabelMap = {
    "Storage Title": t("storage.storage_title", "Storage Title"),
    "Bucket Name": t("storage.bucket_name", "Bucket Name"),
    "Bucket Prefix": t("storage.bucket_prefix", "Bucket Prefix"),
    "Region Name": t("storage.region_name", "Region Name"),
    "S3 Endpoint": t("storage.s3_endpoint", "S3 Endpoint"),
    "Access Key ID": t("storage.access_key_id", "Access Key ID"),
    "Secret Access Key": t("storage.secret_access_key", "Secret Access Key"),
    "Session Token": t("storage.session_token", "Session Token"),
    "SSE KMS Key ID": t("storage.sse_kms_key_id", "SSE KMS Key ID"),
    "File Filter Regex": t("storage.file_filter_regex", "File Filter Regex"),
    "Treat every bucket object as a source file": t("storage.treat_bucket_as_source", "Treat every bucket object as a source file"),
    "Recursive scan": t("storage.recursive_scan", "Recursive scan"),
    "Use pre-signed URLs": t("storage.use_presigned_urls", "Use pre-signed URLs"),
    "Expiration minutes": t("storage.expiration_minutes", "Expiration minutes"),
    "Can delete objects from storage": t("storage.can_delete_objects", "Can delete objects from storage"),
    "Container Name": t("storage.container_name", "Container Name"),
    "Container Prefix": t("storage.container_prefix", "Container Prefix"),
    "Account Name": t("storage.account_name", "Account Name"),
    "Account Key": t("storage.account_key", "Account Key"),
    "Password": t("storage.password", "Password"),
    "Path": t("storage.path", "Path"),
    "Host": t("storage.host", "Host"),
    "Port": t("storage.port", "Port"),
    "Absolute local path": t("storage.local_path", "Absolute local path"),
    "Google Application Credentials, leave blank to use default credentials (ADC)": t("storage.google_credentials", "Google Application Credentials, leave blank to use default credentials (ADC)"),
    "Google Project ID": t("storage.google_project_id", "Google Project ID"),
  };

  const storageFieldDescMap = {
    "If unchecked, treat every bucket object as a JSON-formatted task. Optional": t("storage.treat_as_source_desc", "If unchecked, treat every bucket object as a JSON-formatted task. Optional"),
    "Perform recursive scan over the bucket content": t("storage.recursive_scan_desc", "Perform recursive scan over the bucket content"),
    "If unchecked, annotations will not be deleted from storage": t("storage.can_delete_objects_desc", "If unchecked, annotations will not be deleted from storage"),
  };

  const translateFields = (sections) => {
    if (!Array.isArray(sections)) return sections;
    return sections.map(section => {
      const newSection = { ...section };
      if (newSection.fields) {
        newSection.fields = newSection.fields.map(field => {
          if (!field) return field;
          const newField = { ...field };
          if (newField.label && storageFieldLabelMap[newField.label]) {
            newField.label = storageFieldLabelMap[newField.label];
          }
          if (newField.description && storageFieldDescMap[newField.description]) {
            newField.description = storageFieldDescMap[newField.description];
          }
          return newField;
        });
      }
      if (newSection.columns) {
        newSection.columns = newSection.columns.map(col => {
          if (!col || !col.fields) return col;
          return {
            ...col,
            fields: col.fields.map(field => {
              if (!field) return field;
              const newField = { ...field };
              if (newField.label && storageFieldLabelMap[newField.label]) {
                newField.label = storageFieldLabelMap[newField.label];
              }
              if (newField.description && storageFieldDescMap[newField.description]) {
                newField.description = storageFieldDescMap[newField.description];
              }
              return newField;
            }),
          };
        });
      }
      return newSection;
    });
  };

  useEffect(() => {
    api
      .callApi("storageForms", {
        params: {
          target,
          type,
        },
      })
      .then((formFields) => setFormFields(translateFields(formFields ?? [])));
  }, [type]);

  const storageTypeSelect = {
    columnCount: 1,
    fields: [
      {
        skip: true,
        type: "select",
        name: "storage_type",
        label: t("storage.storage_type", "Storage Type"),
        disabled: !!storage,
        options: storageTypes.map(({ name, title }) => ({
          value: name,
          label: title,
        })),
        value: storage?.type ?? type,
        onChange: (e) => {
          setType(e.target.value);
        },
      },
    ],
  };

  const validateStorageConnection = useCallback(async () => {
    setChecking(true);
    setConnectionValid(null);

    const form = formRef.current;

    if (form && form.validateFields()) {
      const body = form.assembleFormData({ asJSON: true });
      const type = form.getField("storage_type").value;

      if (isDefined(storage?.id)) {
        body.id = storage.id;
      }

      // we're using api provided by the form to be able to save
      // current api context and render inline erorrs properly
      const response = await form.api.callApi("validateStorage", {
        params: {
          target,
          type,
        },
        body,
      });

      if (response !== null) setConnectionValid(true);
      else setConnectionValid(false);
    }
    setChecking(false);
  }, [formRef, target, type, storage]);

  const action = useMemo(() => {
    return storage ? "updateStorage" : "createStorage";
  }, [storage]);

  return (
    <Form.Builder
      ref={formRef}
      action={action}
      params={{ target, type, project, pk: storage?.id }}
      fields={[storageTypeSelect, ...(formFields ?? [])]}
      formData={{ ...(storage ?? {}) }}
      skipEmpty={false}
      onSubmit={onSubmit}
      autoFill="off"
      autoComplete="off"
    >
      <Input type="hidden" name="project" value={project} />
      <Form.Actions
        valid={connectionValid}
        extra={
          connectionValid !== null && (
            <Block name="form-indicator">
              <Oneof value={connectionValid}>
                <Elem tag="span" mod={{ type: "success" }} name="item" case={true}>
                  {t("storage.connection_success", "Successfully connected!")}
                </Elem>
                <Elem tag="span" mod={{ type: "fail" }} name="item" case={false}>
                  {t("storage.connection_failed", "Connection failed")}
                </Elem>
              </Oneof>
            </Block>
          )
        }
      >
        <Input type="hidden" name="project" value={project} />
        <Button.Group className={rootClass.elem("buttons")}>
          <Button type="button" waiting={checking} onClick={validateStorageConnection}>
            {t("storage.check_connection", "Check Connection")}
          </Button>
          <Button type="submit" look="primary">
            {storage ? t("storage.save_storage", "Save") : t("storage.add_storage", "Add Storage")}
          </Button>
        </Button.Group>
      </Form.Actions>

      <InlineError />
    </Form.Builder>
  );
});
