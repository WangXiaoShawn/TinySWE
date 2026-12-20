# 把几个 dict 合并成一个新的 dict。
# 名字相同时，后面的盖住前面的。但如果两边的值都是 dict，就不整个盖掉，而是往里一层继续合并。
#
# 例子：
#   recursive_merge({"info": {"a": 1}}, {"info": {"b": 2}})
#   得到 {"info": {"a": 1, "b": 2}}
#   如果只是简单地盖住，会得到 {"info": {"b": 2}}，a 就丢了。
def recursive_merge(*dictionaries: dict) -> dict:
    result = {}
    for dictionary in dictionaries:
        for key, value in dictionary.items():
            both_are_dicts = key in result and isinstance(result[key], dict) and isinstance(value, dict)
            if both_are_dicts:
                result[key] = recursive_merge(result[key], value)  # 函数调用自己：对里面这一层做同样的合并
            else:
                result[key] = value
    return result
