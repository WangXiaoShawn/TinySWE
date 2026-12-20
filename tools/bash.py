# bash 工具的说明书：告诉 LLM 这个工具叫什么、做什么、有什么参数。
#
# 为什么单独放在 tools/，不放在 Model 里：
#    工具叫什么、有什么参数，和用哪家 API 没有关系，换一个 Model 也不用改。
#    和 API 有关的只有“外面怎么包装”，那一步留在 Model 里做。
#
# 三个字段：
#    name         工具名。LLM 调用工具时会写这个名字
#    description  给 LLM 看的一句说明，它靠这句话决定什么时候用这个工具
#    parameters   参数的规定，用的是 JSON Schema 的写法。这里的意思是：
#                 参数是一个对象，里面有一个字符串类型的 command，而且 command 必须给
BASH_TOOL = {
    "name": "bash",
    "description": "Execute a bash command",
    "parameters": {
        "type": "object",
        "properties": {"command": {"type": "string", "description": "The bash command to execute"}},
        "required": ["command"],
    },
}
