import { useCallback, useState } from "react";
import { Button } from "../../../components";
import { useAPI } from "../../../providers/ApiProvider";
import { Description } from "../../../components/Description/Description";
import { Block } from "../../../utils/bem";

export const StartModelTraining = ({ backend }) => {
  const api = useAPI();
  const [response, setResponse] = useState(null);

  const onStartTraining = useCallback(
    async (backend) => {
      const res = await api.callApi("trainMLBackend", {
        params: {
          pk: backend.id,
        },
      });

      setResponse(res.response || {});
    },
    [api],
  );

  return (
    <Block name="test-request">
      <Description style={{ marginTop: 0, maxWidth: 680 }}>
        你将手动触发模型训练流程。该操作会按 ML Backend 中 train 方法的实现开始训练阶段，请确认后再执行。
        <br />
        <br />
        *注意：当前界面不提供内置训练进度反馈，需要在模型自身工具与运行环境中查看训练过程。
      </Description>

      {response || (
        <Button
          onClick={() => {
            onStartTraining(backend);
          }}
        >
          开始训练
        </Button>
      )}

      {response && (
        <>
          <pre>请求已发送！</pre>
          <pre>响应：{JSON.stringify(response, null, 2)}</pre>
        </>
      )}
    </Block>
  );
};
