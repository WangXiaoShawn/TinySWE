from typing import Any, Protocol


class Model(Protocol):
    """负责“想”：把对话发给 LLM，拿回要执行的命令。"""

    config: Any  # 自己的设置（模型名、参数等），serialize 时会存进轨迹

    def query(self, messages: list[dict[str, str]], **kwargs) -> dict: ...
    # 目的：把整段对话发给 LLM，拿回 LLM 的一条回复，回复里带着要执行的命令（actions）。
    #       Agent 每一轮循环调用一次。
    #
    # 参数 messages：整段对话。一个 list，每个元素是一条消息（dict）：
    #      messages = [
    #          {"role": "system",    "content": "你是一个会用 bash 的助手..."},
    #          {"role": "user",      "content": "任务：修好 bug"},
    #          {"role": "assistant", "content": "...", "tool_calls": [...]},
    #          {"role": "tool",      "content": "命令输出...", "tool_call_id": "call_1"},
    #          ...  每轮往后追加
    #      ]
    #    为什么发“整段”，不是只发最后一句：
    #      LLM 的 API 不记得上一次请求，每次都要把历史全部重发。
    #      所以对话历史由 Agent 保存，Model 自己不存任何对话。
    #      好处：Model 随时能换（真模型 → 测试用的假模型），换了也不会丢历史；
    #            messages 本身就是完整记录，保存轨迹时直接存下来就行。
    #    为什么是这种 dict：
    #      这是 OpenAI 的消息格式。litellm 认这个格式，再替你翻译给 Claude、Gemini 等。
    #    注意：类型写的是 list[dict[str, str]]，但实际上 value 不全是 str，
    #      比如 tool_calls 是 list，extra 是 dict。这里的类型写得比较宽松。
    #
    # 参数 **kwargs：只对这一次调用生效的额外参数（比如 temperature）。
    #    为什么要有：config 里有一份默认参数，这里传进来的会覆盖默认的。
    #      接口不用改，就能临时换参数。
    #
    # 返回：一条消息（dict），不是 list，也不是字符串：
    #      {"role": "assistant", "content": "...", "tool_calls": [...],
    #       "extra": {"actions": [{"command": "ls", "tool_call_id": "call_1"}], "cost": 0.001, ...}}
    #    为什么是一条 dict：
    #      输入是“一串消息”，输出是“新的一条消息”。它和 messages 里的元素格式一样，
    #      Agent 直接 append 到 list 末尾就行，不用再转换。
    #    为什么不是字符串：
    #      除了文字，还要带回 tool_calls、解析好的命令、花费。一个字符串放不下这些。
    #    extra 是什么：
    #      程序自己用的字段，放 actions、cost 等。发给 API 之前会被去掉，LLM 看不到它。
    #    回复格式不对时（比如 LLM 没有给命令）：
    #      不返回，而是抛出 FormatError 异常，异常里带一条“请用正确格式”的提醒消息。
    #      Agent 接住后把提醒加进对话，LLM 下一轮就能看到并改正。
    #
    # 为什么这样设计：命令（actions）在 Model 里解析好，再交给 Agent。
    #    怎么从回复里拿到命令，每种模型不一样：
    #      支持 tool call 的模型     读回复里的 tool_calls
    #      只会输出文字的模型        用正则从文字里找代码块
    #      用 Responses API 的模型   读另一种结构
    #    这些差别全部留在 Model 里面。Agent 只管去 extra["actions"] 拿命令，
    #    不用知道是哪种模型 → 同一个 Agent 能配任何模型。

    def format_message(self, **kwargs) -> dict: ...
    # 目的：把 role、content 等字段包成一条消息（dict）。
    #       Agent 开始运行时用它造出头两条消息：system（你是谁）和 user（任务是什么）。
    #
    # 参数 **kwargs：消息的各个字段，按名字传进来：
    #      format_message(role="system", content="你是一个会用 bash 的助手...")
    #      format_message(role="exit", content="出错了", extra={"exit_status": "KeyError"})
    #    为什么用 **kwargs，不写成 (role, content)：
    #      不同消息的字段不一样，比如有的消息还带 extra。
    #      不限制字段，以后消息要多带一个字段，接口不用改。
    #
    # 返回：一条消息（dict），例如 {"role": "user", "content": "任务：修好 bug"}。
    #    为什么是 dict：和 messages 里的元素格式一样，Agent 可以直接追加进对话。
    #
    # 为什么这样设计：为什么不让 Agent 自己写 {"role": ..., "content": ...}？
    #    一条消息长什么样，是 API 决定的，不同模型不一样。
    #    例如内容里有图片时，content 不能是一个字符串，要变成这样的 list：
    #      [{"type": "text", "text": "..."}, {"type": "image_url", "image_url": {...}}]
    #    这些格式只有 Model 知道。所以“造消息”交给 Model，
    #    Agent 只说“我要一条什么角色、什么内容的消息”。

    def format_observation_messages(
        self, message: dict, outputs: list[dict], template_vars: dict | None = None
    ) -> list[dict]: ...
    # 目的：把命令的执行结果包成消息，下一轮发给 LLM，让它看到命令输出了什么。
    #
    # 参数 message：LLM 刚才的那条回复（就是 query 的返回值）。
    #    为什么要传它：它的 extra["actions"] 里有每条命令的 tool_call_id。
    #      API 规定：每个结果都要写明“我是哪一个 tool call 的结果”，对不上就报错。
    #
    # 参数 outputs：每条命令的执行结果。一个 list，每个元素是 Environment.execute 返回的 dict：
    #      [{"output": "a.py\nb.py\n", "returncode": 0, "exception_info": ""}, ...]
    #    为什么是 list：LLM 一次回复可以给多条命令，一条命令一个结果，顺序和 actions 相同。
    #    如果中途停下了，outputs 会比 actions 少，缺的那几条要补成“没有执行”，
    #      因为每个 tool call 都必须有一个结果。
    #
    # 参数 template_vars：填模板用的变量（dict），可以不传。
    #    为什么要有：结果不是原样丢给 LLM，而是先套一个模板，例如：
    #      <returncode>{{output.returncode}}</returncode><output>{{output.output}}</output>
    #      模板可以做更多事：输出太长时只留头和尾，或者顺便告诉 LLM 已经用了几步。
    #      这些额外的变量由 Agent 汇总好，从这里传进来。
    #
    # 返回：一个 list，一条命令对应一条消息：
    #      [{"role": "tool", "tool_call_id": "call_1", "content": "<returncode>0</returncode>..."}]
    #    为什么是 list：N 条命令 → N 条消息，Agent 一次把它们全部追加进对话。
    #
    # 为什么这样设计：为什么这件事归 Model，不归 Environment 或 Agent？
    #    结果消息长什么样，也是 API 决定的：
    #      支持 tool call 的模型     role 是 "tool"，要带 tool_call_id
    #      只会输出文字的模型        role 是 "user"
    #      用 Responses API 的模型   又是另一种结构
    #    Environment 只管执行，交回原始结果（output、returncode）；
    #    Model 负责把原始结果变成 LLM 能读的消息。
    #    这样换模型不用改 Environment，换 Environment 也不用改 Model。

    def get_template_vars(self, **kwargs) -> dict[str, Any]: ...
    # 目的：交出 Model 这边能给模板填空用的变量。
    #    背景：提示词是模板，里面有 {{task}}、{{model_name}} 这样的空，发给 LLM 前要填上真实的值。
    #
    # 参数 **kwargs：预留的位置，调用时可以临时多加几个变量。现在 Agent 调用时不传。
    #
    # 返回：一个 dict，变量名 → 值，一般就是自己的 config 转成的 dict：
    #      {"model_name": "anthropic/claude-haiku-5-5", "model_kwargs": {...}, ...}
    #    为什么是 dict：Agent 要把自己的、Environment 的、Model 的变量合并成一个大 dict，
    #      再交给模板。dict 最容易合并。
    #
    # 为什么这样设计：每个组件只交出自己知道的变量，由 Agent 合并。
    #    Agent 不用知道 Model 有哪些设置。
    #    Model 以后多了一项设置，模板里马上就能用，Agent 一行都不用改。

    def serialize(self) -> dict: ...
    # 目的：把自己的配置变成 dict，存进轨迹文件。
    #       以后打开轨迹，就能知道这次运行用的是哪个模型、什么参数，可以照着再跑一次。
    #
    # 参数：没有。只需要读自己的 config。
    #
    # 返回：一个多层的 dict：
    #      {"info": {"config": {"model": {...全部配置...}, "model_type": "包名.类名"}}}
    #    为什么要包这么多层：
    #      Agent、Model、Environment 各返回一个这样的 dict，Agent 把三个合并成一个。
    #      三个都放在 info → config 下面，但 key 不同（agent / model / environment），
    #      合并时各占各的位置，不会互相覆盖。
    #    为什么有 model_type：配置相同，类也可能不同。记下完整的类名，才知道当时用的是哪个类。
    #    要求：里面只能有 dict、list、字符串、数字这些，因为轨迹最后要写成 JSON 文件。
    #
    # 为什么这样设计：要存什么，每个组件自己最清楚，所以各存各的。
    #    Agent 只负责合并，不用知道 Model 里面有什么。
