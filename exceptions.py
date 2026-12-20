class InterruptAgentFlow(Exception):
    """打断 agent 正常的一轮，并带上要加进对话的消息。"""

    # 目的：创建一个“打断通知”，里面装着要加进对话的消息。
    #
    # 参数 *messages：一条或多条消息（dict），格式和对话里的消息一样：
    #      FormatError({"role": "user", "content": "请用正确的格式..."})
    #    为什么带的是消息，不是一句报错文字：
    #      Agent 接住这个异常后，要做的事就是把这些消息加进对话。
    #      抛出的一方直接把消息准备好，Agent 不用知道是哪一种打断，原样追加就行。
    #    为什么是 *messages：有时要带不止一条，用 * 就可以传任意多条。
    #
    # 返回：没有。消息存在 self.messages 里，Agent 从这里取。
    #
    # 为什么这样设计：为什么用异常，不用返回值？
    #    打断可能发生在很深的地方（Model 解析回复时、Environment 执行命令时）。
    #    用异常，可以从那里直接跳回 Agent 的主循环，中间每一层都不用写判断。
    def __init__(self, *messages: dict):
        self.messages = messages
        super().__init__()


class FormatError(InterruptAgentFlow):
    """LLM 的回复格式不对，比如没有给命令。带的消息是给 LLM 的提醒，它下一轮会看到。"""


class Submitted(InterruptAgentFlow):
    """任务完成了。带的消息里是最后提交的结果，Agent 看到这条消息就结束循环。"""


class LimitsExceeded(InterruptAgentFlow):
    """超过了步数或花费的上限。带的是一条 exit 消息，Agent 看到这条消息就结束循环。"""
