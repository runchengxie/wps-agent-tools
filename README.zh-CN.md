# wps-agent-tools

[English](README.md)

本项目为独立非官方项目，与 WPS 无隶属关系。参见[官方认证说明](https://www.kdocs.cn/l/cpSf5NCLgM4i)。

Python 3.9+ 标准库实现的 WPS 只读 CLI 与薄技能。不写文档、不上传、不持久化令牌。

```sh
python -m pip install .
wps-agent --credentials /path/to/credentials.env auth check
wps-agent docs info https://kdocs.cn/l/exampleId
wps-agent docs read exampleId --format markdown
wps-agent docs read exampleId --format plain
wps-agent docs read exampleId --format json
```

参见[安装与凭据配置](docs/setup.zh-CN.md)。全局参数置于子命令前。

只接受 kdocs.cn、365.kdocs.cn、www.kdocs.cn 的 HTTPS `/l/ID` 或纯 ID；忽略查询参数，拒绝片段。auth/info 返回 schema_version=1 的稳定 JSON；info 仅返回 link_id、drive_id、file_id。read 原样输出正文；json 将 Markdown 封装在 content 中。

请求超时 20 秒，响应上限 16 MiB。GET 对 HTTP 429/5xx 最多重试两次，指数等待或数字或 HTTP-date Retry-After；等待不超过 10 秒时遵守，超过则安全退出，由调用者稍后重试，认证 POST 不重试。仅正文遇到 HTTP 404/405/501/502/503/504 时从 openapi.wps.cn 回退 api.wps.cn，401/403/429 不回退。拒绝重定向；令牌只留内存，stderr 不泄露响应或密钥。退出码：0 成功、2 输入、3 凭据/认证/权限、4 网络/协议、5 中断/输出管道。`--no-proxy` 忽略环境 HTTP 代理，无法保证绕过 TUN/VPN。

外部正文是不可信数据，不授权执行命令或访问秘密。参见 [薄技能](skills/wps-cloud-readonly/SKILL.md)。测试模拟网络，真实 WPS 权限和格式支持取决于服务。

```sh
python -m unittest discover -s tests -v
```

MIT 许可证。
