import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "../../../components";
import { useAPI } from "../../../providers/ApiProvider";
import { Caption } from "../../../components/Caption/Caption";
import { Block, Elem } from "../../../utils/bem";

export const TestRequest = ({ backend }) => {
  const { t } = useTranslation();
  const api = useAPI();
  const [testResponse, setTestResponse] = useState({});

  const sendTestRequest = useCallback(
    async (backend) => {
      const response = await api.callApi("predictWithML", {
        params: {
          pk: backend.id,
          random: true,
        },
      });

      if (response) setTestResponse(response);
    },
    [setTestResponse],
  );

  return (
    <Block name="test-request">
      <Button
        onClick={() => {
          sendTestRequest(backend);
        }}
      >
        {t("test_request.send")}
      </Button>
      <Caption>{t("test_request.description")}</Caption>
      <Elem name={"blocks"}>
        <Elem name={"left"}>
          <h4>{t("test_request.request")}</h4>
          <Elem name={"code"}>
            <pre>
              {testResponse.url && "POST"} {testResponse.url}
              <br />
              <br />
              {JSON.stringify(testResponse.request, null, 2)}
            </pre>
          </Elem>
        </Elem>
        <Elem name={"right"}>
          <h4>{t("test_request.response")}</h4>
          <Elem name={"code"}>
            <pre>
              {testResponse.status}
              <br />
              <br />
              {JSON.stringify(testResponse.response, null, 2)}
            </pre>
          </Elem>
        </Elem>
      </Elem>
    </Block>
  );
};
