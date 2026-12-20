import os  # 读系统的环境变量和当前目录
import platform  # 取系统信息（什么系统、什么版本），给模板填空用
import signal  # 信号：用来强制结束进程
import subprocess  # 运行一条命令，拿到它的输出和返回码
from typing import Any  # 类型标注用，表示“任意类型”

from pydantic import BaseModel, ConfigDict  # 配置类的基类：创建时自动检查类型，还能一步转成 dict

from exceptions import Submitted  # 任务完成时抛出的异常


class LocalEnvironmentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")  # 配置里出现不认识的名字就报错，防止写错了名字却没发现
    cwd: str = ""  # 在哪个目录执行命令。空着就用当前目录
    env: dict[str, str] = {}  # 额外的环境变量
    timeout: int = 30  # 一条命令最多运行多少秒


class LocalEnvironment:
    def __init__(self, **kwargs):
        self.config = LocalEnvironmentConfig(**kwargs)

    # 在本机执行一条命令，返回输出、返回码和异常信息。任务完成时抛出 Submitted
    def execute(self, action: dict, cwd: str = "") -> dict[str, Any]:
        # 在哪个目录执行：调用时给了就用它，没给就用配置里的，都没有就用当前目录
        if cwd == "":
            cwd = self.config.cwd
        if cwd == "":
            cwd = os.getcwd()
        env_vars = dict(os.environ)  # 复制一份系统的环境变量
        env_vars.update(self.config.env)  # 再加上配置里额外给的
        process = subprocess.Popen(
            action["command"],
            shell=True,  # 交给 shell 执行，才能用 &&、|、> 这些写法
            cwd=cwd,
            env=env_vars,
            stdout=subprocess.PIPE,  # 把输出接回来，不直接打印到屏幕
            stderr=subprocess.STDOUT,  # 错误信息也并进输出里
            encoding="utf-8",  # 把输出转成文字
            errors="replace",  # 遇到转不了的字符就换成一个替代符号，不报错
            start_new_session=True,  # 让这条命令和它启动的子进程自成一组，需要时可以整组结束
        )
        try:
            # communicate：等命令结束，最多等 timeout 秒。它返回两样东西：输出和错误信息。
            # 错误信息已经并进输出里了，第二样用不到，所以用 _ 接住
            stdout, _ = process.communicate(timeout=self.config.timeout)
            output = {"output": stdout, "returncode": process.returncode, "exception_info": ""}
        except subprocess.TimeoutExpired as e:
            # 超时不让程序停下：把它当成一个结果交回去，LLM 看到后可以换一种做法
            self._kill_process_group(process)
            stdout, _ = process.communicate()  # 取回超时之前已经输出的内容
            output = {
                "output": stdout,
                "returncode": -1,
                "exception_info": f"An error occurred while executing the command: {e}",
            }
        except KeyboardInterrupt:
            # 用户按了 Ctrl+C。这条命令自成一组，收不到 Ctrl+C，所以由我们来结束它，再把打断继续往外送
            self._kill_process_group(process)
            process.wait()
            raise
        self._check_finished(output)
        return output

    # 结束这条命令，以及它启动的所有子进程
    def _kill_process_group(self, process: subprocess.Popen):
        try:
            os.killpg(process.pid, signal.SIGKILL)  # killpg：给一整组进程发信号。SIGKILL：强制结束
        except (ProcessLookupError, PermissionError):
            pass  # 这一组进程刚好都已经结束了，没有可以结束的。不算出错

    # 检查任务是不是完成了：输出的第一行是约定好的那句话，就抛出 Submitted
    def _check_finished(self, output: dict):
        if output["returncode"] != 0:
            return  # 命令失败了，不算完成
        text = output["output"].lstrip()  # 去掉开头的空白
        lines = text.splitlines(keepends=True)  # 按行切成 list，每行末尾的换行保留
        if len(lines) == 0:
            return  # 没有任何输出，不算完成
        first_line = lines[0].strip()  # 第一行，去掉两头的空白和换行
        if first_line != "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
            return  # 第一行不是约定好的那句话，不算完成
        rest_lines = lines[1:]  # 第一行之后的所有行
        submission = "".join(rest_lines)  # 重新接成一段文字，就是最后提交的结果
        message = {
            "role": "exit",
            "content": submission,
            "extra": {"exit_status": "Submitted", "submission": submission},
        }
        raise Submitted(message)

    # 交出能给模板填空用的变量：配置、系统信息、环境变量。名字相同时，后放进去的盖住先放的
    def get_template_vars(self, **kwargs) -> dict[str, Any]:
        template_vars = self.config.model_dump()
        template_vars.update(platform.uname()._asdict())  # 系统信息，例如 system 是 "Darwin"
        template_vars.update(os.environ)
        template_vars.update(kwargs)
        return template_vars

    # 把自己的设置变成 dict，存进轨迹文件
    def serialize(self) -> dict:
        return {
            "info": {
                "config": {
                    "environment": self.config.model_dump(mode="json"),
                    "environment_type": f"{self.__class__.__module__}.{self.__class__.__name__}",
                }
            }
        }
