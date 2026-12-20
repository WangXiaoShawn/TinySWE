from pathlib import Path
from typing import Any, Protocol


class Agent(Protocol):
    """负责“管”：把 Model 和 Environment 串成循环，管住步数、花费和什么时候结束。"""

    config: Any  # 自己的设置（模板、step_limit、cost_limit 等）

    def run(self, task: str, **kwargs) -> dict: ...
    # 目的：整个 agent 的入口。从一个任务开始，一轮一轮地循环
    #       （问 LLM → 执行命令 → 把结果告诉 LLM），直到结束。
    #
    # 参数 task：任务描述，一段文字，例如 "修好登录页面的 bug"。
    #    为什么是 str：它会被填进提示词模板的 {{task}}，成为发给 LLM 的第二条消息。
    #
    # 参数 **kwargs：其他要填进模板的变量。
    #    为什么要有：不同场景的模板要用不同的变量。有了它，多传一个变量不用改接口。
    #
    # 返回：一个 dict：
    #      {"exit_status": "Submitted", "submission": "最后提交的内容"}
    #      exit_status  是怎么结束的：Submitted（正常提交）、LimitsExceeded（超出上限）等
    #      submission   提交的内容；没有提交就是 ""
    #    为什么只返回这两项：
    #      调用方只关心“做完了没有、交了什么”。完整的过程在轨迹文件里。
    #    为什么是 dict：以后要多返回一项，加一个 key 就行，调用方的代码不用改。
    #
    # 为什么这样设计：
    #    调用方只需要这一个方法：准备好 Model 和 Environment，调用 run(task)，等结果。
    #      循环怎么转、什么时候停，全部在 Agent 里面。
    #    Model 和 Environment 不在参数里：它们在创建 Agent 时就交给它了。
    #      一个 Agent 固定配一套 Model 和 Environment，run 只管任务。

    def save(self, path: Path | None, *extra_dicts) -> dict: ...
    # 目的：把整条轨迹（全部消息、三个组件的配置、花费、结果）存成一个 JSON 文件。
    #
    # 参数 path：存到哪个文件。
    #    为什么可以是 None：None 表示不写文件。
    #      有时不需要文件（比如测试），但还是想拿到整理好的数据（见返回值）。
    #
    # 参数 *extra_dicts：额外要一起存的 dict，可以传任意多个，会合并进最后的数据里。
    #    为什么要有：有些信息 Agent 自己不知道，只有调用方知道。
    #      例如批量跑评测时，这一条轨迹对应的是哪一道题：{"instance_id": "..."}
    #
    # 返回：一个 dict，就是整理好的全部数据。不管有没有写文件，都返回。
    #    为什么要返回：调用方可以直接用，不用再去读文件。
    #
    # 为什么这样设计：
    #    为什么 save 要写进接口：Agent 自己会调用它，外面的脚本也要调用它，
    #      比如跑完之后把额外的信息补存进去。
    #    Agent 在每一轮结束时都存一次，不是只在最后存：
    #      程序中途崩溃了，之前的过程也还留在文件里。
