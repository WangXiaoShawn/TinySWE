# 启动脚本：读配置，把 Model、Environment、Agent 组装起来，运行一个任务。
# 运行（先进入 tiny-swe 文件夹）：../.venv/bin/python Mini_swe_agent.py
#
# 设置和提示词都在 config 文件夹的 YAML 文件里，改它们不用动这个文件。
# 注意：这是基础版。LLM 给的命令会直接在这台电脑上执行，执行前不会问你，过程也不显示。

from pathlib import Path  # 表示文件路径

from agents import get_agent  # 按配置造出 Agent
from environments import get_environment  # 按配置造出 Environment
from models import get_model  # 按配置造出 Model
from utils.config import load_configs  # 读配置文件，并合并成一个 dict

# 用哪几份配置。按顺序合并，名字相同时后面的盖住前面的。每一项有两种写法：
#   配置文件的名字，在 config 文件夹里找。例如 "default" 就是 config/default.yaml
#   "名字=值"，直接改某一项。例如 "agent.step_limit=30"
# "local" 是 config/local.yaml：命令直接在这台电脑上执行
# "secrets" 是 config/secrets.yaml，里面放 LLM 服务的密钥
CONFIG_SPECS = ["default", "local", "secrets"]

PROJECT_DIR = Path(__file__).resolve().parent  # 这个文件所在的文件夹


# 配置里的路径是相对于项目文件夹写的。这里把它们换成完整的路径，并把工作文件夹交给 Environment
def prepare_paths(config: dict):
    workspace = PROJECT_DIR / config["run"]["workspace"]
    workspace.mkdir(parents=True, exist_ok=True)  # 文件夹不存在就先建好
    if "output_path" in config["agent"]:
        config["agent"]["output_path"] = str(PROJECT_DIR / config["agent"]["output_path"])
    config["environment"]["cwd"] = str(workspace)  # 命令在工作文件夹里执行


def main():
    # 1. 读配置
    print("使用的配置：", CONFIG_SPECS)
    config = load_configs(CONFIG_SPECS)
    for section in ("run", "agent", "model", "environment"):
        if section not in config:
            raise ValueError(f"配置里缺少 {section} 这一段")
    if config["model"].get("api_key", "") == "":
        raise ValueError("配置里没有密钥。请打开 config/secrets.yaml，把你的 API key 填在 api_key 后面的引号里")
    prepare_paths(config)

    task = input("请输入任务：")

    # 2. 按配置造出三个部件。用哪个类、每个类怎么设置，都由配置决定
    model = get_model(config["model"])
    env = get_environment(config["environment"])
    agent = get_agent(model, env, config["agent"])

    # 3. 运行
    print("运行中……基础版不显示过程。结束后可以打开轨迹文件，看它做了什么。")
    result = agent.run(task)

    # 4. 看结果
    print()
    print("=" * 60)
    print("结束的原因：", result["exit_status"])
    print("提交的内容：", result["submission"])
    stats = agent.save(None)["info"]["model_stats"]  # save(None)：不写文件，只把整理好的轨迹数据交回来
    print("问了 LLM 几次：", stats["api_calls"])
    print("一共花费（美元）：", round(stats["instance_cost"], 6))
    if "output_path" in config["agent"]:
        print("轨迹文件：", config["agent"]["output_path"])


if __name__ == "__main__":
    main()
