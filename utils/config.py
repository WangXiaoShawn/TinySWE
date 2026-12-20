import json  # 把 "0.5"、"true" 这样的文字变成数字、真假值
from pathlib import Path  # 表示文件路径

import yaml  # 读 YAML 格式的配置文件

from utils.merge import recursive_merge  # 把几个 dict 一层层合并成一个

CONFIG_DIR = Path(__file__).parent.parent / "config"  # 项目里放配置文件的文件夹


# 读好几份配置，按顺序合并成一个 dict。名字相同时，后面的盖住前面的
def load_configs(specs: list[str]) -> dict:
    configs = []
    for spec in specs:
        configs.append(load_config(spec))
    return recursive_merge(*configs)


# 读一份配置。spec 有两种写法：
#   "default"（或 "default.yaml"，或一个文件的路径）：读这个 YAML 文件
#   "agent.step_limit=30"：不读文件，直接变成 {"agent": {"step_limit": 30}}
def load_config(spec: str) -> dict:
    if "=" in spec:
        return key_value_to_dict(spec)
    path = find_config_file(spec)
    text = path.read_text(encoding="utf-8")
    config = yaml.safe_load(text)  # 把 YAML 文字变成 dict
    if config is None:
        return {}  # 文件是空的
    return config


# 找到配置文件。先按给的路径找，找不到再去 config 文件夹里找
def find_config_file(name: str) -> Path:
    if not name.endswith(".yaml"):
        name = name + ".yaml"
    candidates = [Path(name), CONFIG_DIR / name]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"找不到配置文件 {name}。找过这些位置：{candidates}")


# 把 "agent.step_limit=30" 变成 {"agent": {"step_limit": 30}}。点号表示往里走一层
def key_value_to_dict(spec: str) -> dict:
    key, value = spec.split("=", 1)  # 只在第一个等号处切开：左边是名字，右边是值
    try:
        value = json.loads(value)  # 0.5 变成数字，true 变成 True，[1, 2] 变成 list
    except json.JSONDecodeError:
        pass  # 变不了的（比如 litellm），就保持文字的样子
    names = key.split(".")  # "agent.step_limit" 变成 ["agent", "step_limit"]
    result = {}
    current = result  # current 指着现在走到的那一层
    for name in names[:-1]:  # 除了最后一个名字，每个名字都建一层空的 dict，然后走进去
        current[name] = {}
        current = current[name]
    last_name = names[-1]
    current[last_name] = value  # 最里面那一层，放上值
    return result
