from typing import Any, Protocol


class Environment(Protocol):
    """负责“做”：执行命令，把输出交回来。"""

    config: Any  # 自己的设置（cwd、timeout、镜像等），serialize 时会存进轨迹

    def execute(self, action: dict, cwd: str = "") -> dict[str, Any]: ...
    # 目的：执行一条命令，把结果交回来。
    #
    # 参数 action：一条命令（dict），就是 Model 放在 extra["actions"] 里的一个元素：
    #      {"command": "ls", "tool_call_id": "call_1"}
    #    为什么是 dict，不是字符串 "ls"：
    #      Agent 可以把 action 原样传过来，不用自己拆。
    #      Environment 只读 "command"，其他 key（比如 tool_call_id）不管。
    #      以后 action 要多带一个字段，接口不用改。
    #
    # 参数 cwd：这一条命令在哪个目录下执行。
    #    为什么默认是 ""："" 的意思是“用 config 里设好的默认目录”。
    #      平时不用传；只有某一条命令要临时换目录时才传。
    #
    # 返回：一个 dict：
    #      {"output": "a.py\nb.py\n", "returncode": 0, "exception_info": ""}
    #      output          命令打印的内容，正常输出和报错输出合在一起
    #      returncode      0 表示成功，其他数字表示失败；命令没能跑完（比如超时）是 -1
    #      exception_info  命令没能跑完时的说明；正常时是 ""
    #    为什么是 dict，不是字符串：
    #      LLM 不只要看输出，还要知道命令成功了没有。
    #      dict 可以直接交给模板填空（{{output.returncode}}）。
    #    为什么正常输出和报错输出合在一起：LLM 要按顺序同时看到这两种，才能判断发生了什么。
    #    为什么命令失败或超时也是“返回”，不是抛异常：
    #      命令失败很平常。要把失败原样告诉 LLM，让它自己换办法，程序不能因此停下。
    #
    # 为什么这样设计：
    #    一次只执行一条：接口最简单。LLM 给了多条命令，由 Agent 循环调用。
    #    命令在哪里执行（本机、docker 容器……）藏在 Environment 里面，
    #      Agent 不用知道 → 换一种 Environment，Agent 不用改。
    #    “任务完成”也在这里发现：
    #      LLM 想提交时，会执行一条特殊命令，输出的第一行是约定好的暗号。
    #      最先看到输出的是 Environment，所以由它检查。看到暗号就不返回，
    #      而是抛出 Submitted 异常，Agent 接住后结束循环。

    def get_template_vars(self, **kwargs) -> dict[str, Any]: ...
    # 目的：交出 Environment 这边能给模板填空用的变量。
    #    背景：提示词是模板，里面有 {{system}}、{{cwd}} 这样的空，发给 LLM 前要填上真实的值。
    #
    # 参数 **kwargs：调用时临时多加的变量。合并在最后，所以同名时以它为准。
    #
    # 返回：一个 dict，变量名 → 值。一般包含三部分：
    #      自己的 config      cwd、timeout 等
    #      操作系统的信息      system（Linux / Darwin）、machine 等
    #      系统的环境变量      HOME、PATH 等
    #    为什么是 dict：Agent 要把自己的、Environment 的、Model 的变量合并成一个大 dict，
    #      再交给模板。dict 最容易合并。
    #
    # 为什么这样设计：命令在什么系统上执行，只有 Environment 知道。
    #    提示词要告诉 LLM 这件事（Linux 和 macOS 上有些命令写法不同），
    #    所以这些变量由 Environment 提供，Agent 只负责合并。

    def serialize(self) -> dict: ...
    # 目的：把自己的配置变成 dict，存进轨迹文件。
    #       以后打开轨迹，就能知道命令当时是在哪里、用什么设置执行的，可以照着再跑一次。
    #
    # 参数：没有。只需要读自己的 config。
    #
    # 返回：一个多层的 dict：
    #      {"info": {"config": {"environment": {...全部配置...}, "environment_type": "包名.类名"}}}
    #    为什么要包这么多层：
    #      Agent、Model、Environment 各返回一个这样的 dict，Agent 把三个合并成一个。
    #      三个都放在 info → config 下面，但 key 不同（agent / model / environment），
    #      合并时各占各的位置，不会互相覆盖。
    #    为什么有 environment_type：记下完整的类名，才知道当时是本机执行还是 docker 执行。
    #    要求：里面只能有 dict、list、字符串、数字这些，因为轨迹最后要写成 JSON 文件。
    #
    # 为什么这样设计：要存什么，每个组件自己最清楚，所以各存各的。
    #    Agent 只负责合并，不用知道 Environment 里面有什么。
