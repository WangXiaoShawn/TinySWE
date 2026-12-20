# TinySWE

一个最小的、可以运行的 coding agent。

“最小”指的是从第一性原理出发，只留下不能再少的部分：只用一个 bash 工具，就能实现一个 coding agent。

本项目参考了 [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)，是基于对它的理解和学习写成的。

## 三个部分

| 部分 | 文件 | 管什么 |
| --- | --- | --- |
| LLM | `models/litellm_model.py` | 决策。把上下文发给 LLM，把回复转成要执行的命令 |
| Environment | `environments/local.py` | 执行。在本机运行 bash 命令，交回输出 |
| Agent | `agents/base.py` | 控制循环。维护上下文，一轮一轮地转，直到任务结束 |

## 运行

需要 Python 3.10 或更高。

```bash
pip install litellm jinja2 pydantic pyyaml
cp config/secrets.example.yaml config/secrets.yaml
python Mini_swe_agent.py
```

运行前，打开 `config/secrets.yaml`，把你的 API key 填在 `api_key` 后面的引号里。默认用的是 Anthropic 的模型，所以填 Anthropic 的 key。这个文件不会被提交到 git。

启动后输入一个任务。结束时屏幕上显示结束的原因、问了 LLM 几次、花了多少钱，完整的记录存在 `trajectories/last_run.json`。

> **注意**：LLM 给的命令会直接在你的电脑上执行，执行前不会问你，过程也不显示。先用无害的小任务试。

## 设置

设置和提示词都在 `config/` 里，改它们不用动代码。

| 名字 | 文件 | 默认值 | 管什么 |
| --- | --- | --- | --- |
| `model.model_name` | `default.yaml` | `anthropic/claude-haiku-5-5` | 用哪个 LLM，名字按 litellm 的写法 |
| `agent.step_limit` | `default.yaml` | `20` | 最多问 LLM 多少次。0 表示不限 |
| `agent.cost_limit` | `default.yaml` | `0.5` | 最多花多少美元。0 表示不限 |
| `environment.timeout` | `local.yaml` | `30` | 一条命令最多运行多少秒 |

## 扩展

三个部分各有一份约定，写在 `protocol/` 里，规定这一部分必须有哪些函数。想扩展哪一部分，就只改哪一部分，另外两个不用动：

- 换一个 LLM：照 `protocol/model.py` 写一个新的类，换掉 `LitellmModel`。只是换模型的话，改 `model_name` 就行。
- 换运行环境，比如 Docker：照 `protocol/environment.py` 写一个新的类，换掉 `LocalEnvironment`。
- 增加记忆，或者改循环：在 `BaseAgent` 上面写一个新的类。

新的类写好后，登记到对应文件夹的 `__init__.py` 里，再在配置里把名字换成它。
