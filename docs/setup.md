# Setup

[简体中文](setup.zh-CN.md) · [Home](../README.md)

Install with `python -m pip install .` from the project root.

Global flags precede subcommands. Credential priority: explicit `--credentials`, environment `AGENT_API_KEY`, then `$CONFIG_ROOT/projects/wps-agent/credentials.env`. Without CONFIG_ROOT use `~/.config/wps-agent/credentials.env`. Set CONFIG_ROOT explicitly for your workspace's private configuration. Files contain one nonempty `AGENT_API_KEY=value`, optional matching quotes and full-line comments. No shell evaluation. Use file mode 0600 and private directory mode 0700. Never commit credentials.

Obtain your API key using the [official authentication guide](https://www.kdocs.cn/l/cpSf5NCLgM4i). This independent project is not affiliated with WPS. Create the private credentials file yourself; never paste secrets into chat or command history.

```dotenv
AGENT_API_KEY=replace-with-your-key
```

Run `wps-agent auth check`. No tokens are written to disk. Permissions and document format support depend on WPS. Use `--no-proxy` before subcommands only when appropriate: it disables environment HTTP proxies, not system TUN/VPN routing.
