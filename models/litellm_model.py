import json  # LLM 给的工具参数是一段 JSON 文字，用它转成 dict
from typing import Any  # 类型标注用，表示“任意类型”

import litellm  # 用同一种写法调用 Claude、GPT、Gemini 等各家的 LLM，还能算出花费
from jinja2 import StrictUndefined, Template  # 模板填空：把 {{error}} 换成真实内容；StrictUndefined：填不上就报错 自治州
from pydantic import BaseModel, ConfigDict  # 配置类的基类：创建时自动检查类型，还能一步转成 dict

from exceptions import FormatError  # LLM 的回复格式不对时抛出的异常
from tools.bash import BASH_TOOL  # bash 工具的说明书（名字、说明、参数）


class LitellmModelConfig(BaseModel): # 有默认值的补齐 类型不对会这个会报错
    model_config = ConfigDict(extra="forbid")  # 配置里出现不认识的名字就报错，防止写错了名字却没发现
    model_name: str  # 必填，例如 "anthropic/claude-haiku-5-5"
    api_key: str = ""  # LLM 服务的密钥。它不会被存进轨迹文件，也不会交给模板
    model_kwargs: dict[str, Any] = {}  # 每次调用都带上的默认参数 温度什么
    # 把一条执行结果变成文字的模板。有异常信息（比如命令超时）时，前面多一行 <exception>
    observation_template: str = (
        "{% if output.exception_info %}<exception>{{output.exception_info}}</exception>\n{% endif %}"
        "<returncode>{{output.returncode}}</returncode>\n<output>\n{{output.output}}</output>"
    )
    # LLM 的回复格式不对时，提醒它的模板
    format_error_template: str = "{{error}}"


class LitellmModel:
    def __init__(self, **kwargs): # ：把传进来的“名字=值”打包成一个叫 kwargs
        self.config = LitellmModelConfig(**kwargs) 

    # 把整段对话发给 LLM，返回一条 assistant 消息，extra 里有 actions、这次的花费和完整的回复
    def query(self, messages: list[dict[str, str]], **kwargs) -> dict:
        # extra 是程序自己用的字段，API 不认识，发之前去掉
        #
        api_messages = [] 
        for message in messages:
            api_message = dict(message)  # 复制一份，不改动原来的消息
            api_message.pop("extra", None) # 删除 extra 如果就没有 extra 就是None 没有影响 只看上后面一层的
            api_messages.append(api_message)
        call_kwargs = dict(self.config.model_kwargs)  # 复制一份每次调用都带上的默认参数
        call_kwargs.update(kwargs)  # 再加上这一次调用额外给的参数
        if self.config.api_key != "":
            call_kwargs["api_key"] = self.config.api_key  # 把配置里的密钥交给 litellm
        response = litellm.completion(
            model=self.config.model_name,
            messages=api_messages,
            tools=[{"type": "function", "function": BASH_TOOL}],  # 外面这层包装是 OpenAI 格式要求的
            **call_kwargs,
        ) # call llm
        cost = litellm.completion_cost(response, model=self.config.model_name)
        try:
            actions = self._parse_actions(response.choices[0].message.tool_calls or []) # 一层层拿到
        except FormatError as e:
            # 格式错了，但钱已经花了：把花费和完整的回复放进异常带的消息里，Agent 才能记上
            e.messages[0]["extra"]["cost"] = cost
            e.messages[0]["extra"]["response"] = response.model_dump() # 返回的是一个是一个 Pydantic 模型对象 专成字典
            raise
        message = response.choices[0].message.model_dump()  # 对话里只放 message 这一块
        # response 是完整的原始回复，放在 extra 里存档，不会发给 LLM
        message["extra"] = {"actions": actions, "cost": cost, "response": response.model_dump()}
        return message

    # 从 tool_calls 里取出命令。格式不对就抛出 FormatError
    def _parse_actions(self, tool_calls: list) -> list[dict]:
        if not tool_calls:
            raise self._format_error("No tool calls found in the response. Every response MUST include a tool call.")
        actions = []
        for tool_call in tool_calls:
            if tool_call.function.name != BASH_TOOL["name"]:
                raise self._format_error(f"Unknown tool '{tool_call.function.name}'.")
            try:
                args = json.loads(tool_call.function.arguments)  # arguments 是一段 JSON 文字 如果这个转 json问字
            except json.JSONDecodeError as e:
                raise self._format_error(f"Error parsing tool call arguments: {e}.") from e
            if not isinstance(args, dict) or "command" not in args: # 这个事这个工具特有的
                raise self._format_error("Missing 'command' argument in bash tool call.")
            actions.append({"command": args["command"], "tool_call_id": tool_call.id}) # 这个事这个bash 的必须要的
        return actions

    # 造一个 FormatError，里面带一条给 LLM 看的提醒消息 # 相当于自己纠错
    def _format_error(self, error: str) -> FormatError:
        content = Template(self.config.format_error_template, undefined=StrictUndefined).render(error=error)
        return FormatError({"role": "user", "content": content, "extra": {"interrupt_type": "FormatError"}})

    # 把字段包成一条消息
    def format_message(self, **kwargs) -> dict:
        return kwargs

    # 把命令的执行结果，一一对应地包装成 LLM 能看懂的 tool 消息列表，准备发回给模型继续下一轮对话。
    def format_observation_messages(
        self, message: dict, outputs: list[dict], template_vars: dict | None = None
    ) -> list[dict]:
        actions = message.get("extra", {}).get("actions", [])
        not_executed = {"output": "", "returncode": -1, "exception_info": "action was not executed"}
        if template_vars is None:
            extra_vars = {}  # 没传，就用空字典顶上
        else:
            extra_vars = template_vars  # 传了，就用传进来的字典
        results = []
        for i, action in enumerate(actions): # 不执行的智慧齿线在模型
            # 每个 tool call 都必须有结果，没执行到的命令用“没有执行”代替
            if i < len(outputs):
                output = outputs[i]
            else:
                output = not_executed
            template = Template(self.config.observation_template, undefined=StrictUndefined)  # 造一个模板
            content = template.render(output=output, **extra_vars)  # 填空，得到一段文字
            # tool_call_id 说明这条结果对应 LLM 的哪一次工具调用
            result = {"role": "tool", "tool_call_id": action["tool_call_id"], "content": content}
            results.append(result)
        return results

    # 交出能给模板填空用的变量
    def get_template_vars(self, **kwargs) -> dict[str, Any]:
        return self.config.model_dump(exclude={"api_key"})  # exclude：密钥这一项不交出去

    # 把自己的设置变成 dict，存进轨迹文件
    def serialize(self) -> dict:
        return {
            "info": {
                "config": {
                    "model": self.config.model_dump(mode="json", exclude={"api_key"}),  # 密钥不存进轨迹
                    "model_type": f"{self.__class__.__module__}.{self.__class__.__name__}",
                }
            }
        }


