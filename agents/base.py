import json  # 把轨迹数据转成 JSON 文字，才能存进文件
from pathlib import Path  # 表示文件路径，能直接建文件夹、写文件

from jinja2 import StrictUndefined, Template  # 模板填空；StrictUndefined：填不上就报错
from pydantic import BaseModel, ConfigDict  # 配置类的基类：创建时自动检查类型，还能一步转成 dict

from exceptions import InterruptAgentFlow, LimitsExceeded  # 打断正常一轮的异常；超过上限时抛出的异常
from protocol import Environment, Model  # 协议：说明 Agent 需要什么样的 Model 和 Environment
from utils.merge import recursive_merge  # 把几个 dict 一层层合并成一个


class AgentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")  # 配置里出现不认识的名字就报错，防止写错了名字却没发现
    system_template: str  # 必填。system 消息的模板
    instance_template: str  # 必填。任务消息的模板
    step_limit: int = 0  # 最多问 LLM 多少次。0 表示不限
    cost_limit: float = 3.0  # 最多花多少美元。0 表示不限
    output_path: Path | None = None  # 轨迹文件存到哪。None 表示不存


class BaseAgent:
    # config_class：用哪个配置类。建在 BaseAgent 上面的 Agent 可以换成自己的配置类
    def __init__(self, model: Model, env: Environment, config_class: type = AgentConfig, **kwargs):
        self.config = config_class(**kwargs)
        self.model = model
        self.env = env
        self.messages: list[dict] = []  # 整段对话
        self.cost = 0.0  # 到现在一共花了多少美元
        self.n_calls = 0  # 到现在一共问了 LLM 多少次
        self.extra_template_vars = {}  # run 时传进来的变量（任务等），给模板填空用 # 任务处理模版针对这个任务处理的模版 

    # 入口：从一个任务开始，一轮一轮地循环，直到结束。返回结束的原因和提交的内容
    def run(self, task: str, **kwargs) -> dict:
        self.extra_template_vars = {"task": task}
        self.extra_template_vars.update(kwargs)

        # 对话的开头两条：system 消息和任务消息
        system_content = self._render_template(self.config.system_template)
        task_content = self._render_template(self.config.instance_template)
        self.messages = []
        self.add_messages(
            self.model.format_message(role="system", content=system_content),
            self.model.format_message(role="user", content=task_content),
        )

        while True:
            try:
                self.step()
            except InterruptAgentFlow as e:
                # 正常的一轮被打断了：格式不对、任务完成、超过上限，都走这里
                self._add_cost_from_messages(e.messages)
                self.add_messages(*e.messages)
            finally:
                # finally 里的代码一定会执行，哪怕上面出了没接住的错误。所以每一轮都会存一次轨迹
                self.save(self.config.output_path)
            last_message = self.messages[-1]
            if last_message["role"] == "exit":
                break
        return last_message["extra"]

    # 一轮：问 LLM，然后执行它给的命令
    def step(self):
        message = self.query()
        self.execute_actions(message)

    # 问 LLM 一次，把回复加进对话。问之前先检查有没有超过上限
    def query(self) -> dict:
        step_limit_reached = self.config.step_limit > 0 and self.n_calls >= self.config.step_limit
        cost_limit_reached = self.config.cost_limit > 0 and self.cost >= self.config.cost_limit
        if step_limit_reached or cost_limit_reached:
            exit_message = {
                "role": "exit",
                "content": "LimitsExceeded",
                "extra": {"exit_status": "LimitsExceeded", "submission": ""},
            }
            raise LimitsExceeded(exit_message)
        self.n_calls += 1
        message = self.model.query(self.messages)
        self.cost += message["extra"]["cost"]
        self.add_messages(message)
        return message

    # 逐条执行回复里的命令，把结果包成消息加进对话
    def execute_actions(self, message: dict):
        outputs = []
        for action in message["extra"]["actions"]:
            output = self.env.execute(action)
            outputs.append(output)
        observation_messages = self.model.format_observation_messages(message, outputs, self.get_template_vars())
        self.add_messages(*observation_messages) # 查每一个信息传进去

    # 往对话里加一条或多条消息
    def add_messages(self, *messages: dict):
        for message in messages:
            self.messages.append(message)

    # LLM 的回复格式不对时，钱已经花了，花费放在异常带的消息里。这里把它补记上
    def _add_cost_from_messages(self, messages: tuple[dict, ...]):
        for message in messages:
            extra = message.get("extra", {})
            if "cost" in extra:
                self.cost += extra["cost"]

    # 把三方的变量合在一起，给模板填空用。名字相同时，后放进去的盖住先放的
    def get_template_vars(self) -> dict:
        template_vars = self.config.model_dump()
        template_vars.update(self.env.get_template_vars())
        template_vars.update(self.model.get_template_vars())
        template_vars["n_model_calls"] = self.n_calls
        template_vars["model_cost"] = self.cost
        template_vars.update(self.extra_template_vars)
        return template_vars

    # 把一段模板填好，变成文字
    def _render_template(self, template_text: str) -> str:
        template = Template(template_text, undefined=StrictUndefined)
        return template.render(**self.get_template_vars())

    # 把整条轨迹整理成一个 dict：对话、三方的配置、花费、结果
    def serialize(self, *extra_dicts) -> dict:
        last_extra = {}
        if len(self.messages) > 0:
            last_extra = self.messages[-1].get("extra", {})
        agent_data = {
            "info": {
                "model_stats": {"instance_cost": self.cost, "api_calls": self.n_calls},
                "config": {
                    "agent": self.config.model_dump(mode="json"),
                    "agent_type": f"{self.__class__.__module__}.{self.__class__.__name__}",
                },
                "exit_status": last_extra.get("exit_status", ""),
                "submission": last_extra.get("submission", ""),
            },
            "messages": self.messages,
        }
        # Model 和 Environment 的配置也放在 info.config 下面，所以要一层层合并
        return recursive_merge(agent_data, self.model.serialize(), self.env.serialize(), *extra_dicts)

    # 把轨迹存成 JSON 文件。path 是 None 就不存。不管存不存，都返回整理好的数据
    def save(self, path: Path | None, *extra_dicts) -> dict:
        data = self.serialize(*extra_dicts)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)  # 文件夹不存在就先建好
            json_text = json.dumps(data, indent=2, ensure_ascii=False)  # ensure_ascii=False：中文原样写进文件
            path.write_text(json_text, encoding="utf-8")
        return data
