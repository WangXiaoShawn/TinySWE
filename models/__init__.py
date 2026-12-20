from models.litellm_model import LitellmModel  # 通过 litellm 调用 LLM
from protocol import Model  # 协议，类型标注用

# 配置里写的名字，对应哪个类
MODEL_CLASSES = {"litellm": LitellmModel}


# 按配置造出一个 Model。配置里的 model_class 说明用哪个类，其余的全都交给这个类
def get_model(config: dict) -> Model:
    config = dict(config)  # 复制一份，下面的 pop 就不会改动原来的配置
    class_name = config.pop("model_class")  # 取出 model_class，并把它从配置里拿掉
    if class_name not in MODEL_CLASSES:
        raise ValueError(f"没有 {class_name} 这种 Model。可以用的有：{list(MODEL_CLASSES)}")
    model_class = MODEL_CLASSES[class_name]
    return model_class(**config)
