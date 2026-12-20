from environments.local import LocalEnvironment  # 在本机执行命令
from protocol import Environment  # 协议，类型标注用

# 配置里写的名字，对应哪个类
ENVIRONMENT_CLASSES = {"local": LocalEnvironment}


# 按配置造出一个 Environment。配置里的 environment_class 说明用哪个类，其余的全都交给这个类
def get_environment(config: dict) -> Environment:
    config = dict(config)  # 复制一份，下面的 pop 就不会改动原来的配置
    class_name = config.pop("environment_class")  # 取出 environment_class，并把它从配置里拿掉
    if class_name not in ENVIRONMENT_CLASSES:
        raise ValueError(f"没有 {class_name} 这种 Environment。可以用的有：{list(ENVIRONMENT_CLASSES)}")
    environment_class = ENVIRONMENT_CLASSES[class_name]
    return environment_class(**config)
