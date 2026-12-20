from agents.base import BaseAgent  # 基础版
from protocol import Agent, Environment, Model  # 协议，类型标注用

# 配置里写的名字，对应哪个类
AGENT_CLASSES = {"base": BaseAgent}


# 按配置造出一个 Agent。配置里的 agent_class 说明用哪个类，其余的全都交给这个类
def get_agent(model: Model, env: Environment, config: dict) -> Agent:
    config = dict(config)  # 复制一份，下面的 pop 就不会改动原来的配置
    class_name = config.pop("agent_class")  # 取出 agent_class，并把它从配置里拿掉
    if class_name not in AGENT_CLASSES:
        raise ValueError(f"没有 {class_name} 这种 Agent。可以用的有：{list(AGENT_CLASSES)}")
    agent_class = AGENT_CLASSES[class_name]
    return agent_class(model, env, **config)
