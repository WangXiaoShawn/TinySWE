# TinySWE

A minimal coding agent that runs.

"Minimal" means starting from first principles and keeping only what cannot be removed: a single bash tool is enough to build a coding agent.

This project is modeled on [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) and was written from studying and understanding it.

## Three parts

| Part | File | What it does |
| --- | --- | --- |
| LLM | `models/litellm_model.py` | Decides. Sends the context to the LLM and turns the reply into commands to run |
| Environment | `environments/local.py` | Executes. Runs bash commands on your machine and returns the output |
| Agent | `agents/base.py` | Runs the loop. Keeps the context and goes round after round until the task is done |

## Run

Requires Python 3.10 or later.

```bash
pip install litellm jinja2 pydantic pyyaml
cp config/secrets.example.yaml config/secrets.yaml
python Mini_swe_agent.py
```

Before running, open `config/secrets.yaml` and put your API key between the quotes after `api_key`. The default model is an Anthropic model, so use an Anthropic key.

Type a task at the `请输入任务：` prompt (console messages and code comments are in Chinese). When the run ends, the screen shows why it ended, how many times the LLM was called and what it cost. The full record is saved to `trajectories/last_run.json`.

> **Warning**: Commands from the LLM run directly on your computer. The agent does not ask before running them and does not show them while it works. Try a harmless small task first.

## Settings

Settings and prompts live in `config/`. Changing them needs no code changes.

| Name | File | Default | What it controls |
| --- | --- | --- | --- |
| `model.model_name` | `default.yaml` | `anthropic/claude-haiku-5-5` | Which LLM to use, named the way litellm names models |
| `agent.step_limit` | `default.yaml` | `20` | Maximum number of LLM calls. 0 means no limit |
| `agent.cost_limit` | `default.yaml` | `0.5` | Maximum spend in US dollars. 0 means no limit |
| `environment.timeout` | `local.yaml` | `30` | Maximum number of seconds one command may run |
