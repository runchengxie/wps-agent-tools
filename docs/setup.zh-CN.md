# 安装与配置

[English](setup.md) · [首页](../README.zh-CN.md)

在项目根目录执行 `python -m pip install .`。

全局参数置于子命令前。凭据优先级：显式 `--credentials`、环境 `AGENT_API_KEY`、`$CONFIG_ROOT/projects/wps-agent/credentials.env`。未设置 CONFIG_ROOT 则用 `~/.config/wps-agent/credentials.env`；使用工作区私密配置需显式配置 CONFIG_ROOT。文件只允许单个非空 `AGENT_API_KEY=value`，可加配对引号和整行注释，不执行 shell。文件权限 0600，私密目录 0700，不提交密钥。

通过[官方认证说明](https://www.kdocs.cn/l/cpSf5NCLgM4i)获取 API key。本项目为独立非官方项目，与 WPS 无隶属关系。自行创建私密凭据文件，不要将密钥粘贴到对话或命令历史。

```dotenv
AGENT_API_KEY=replace-with-your-key
```

执行 `wps-agent auth check` 检查认证。不写入磁盘令牌。文档权限与格式支持取决于 WPS。必要时将 `--no-proxy` 放在子命令前：它只禁用环境 HTTP 代理，不绕过系统 TUN/VPN。
