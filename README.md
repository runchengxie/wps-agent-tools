# wps-agent-tools

[简体中文](README.zh-CN.md)

Independent, unofficial project, not affiliated with WPS. See the [official authentication guide](https://www.kdocs.cn/l/cpSf5NCLgM4i).

Python standard-library-only, read-only WPS CLI and thin skill. No writes, uploads or persistent tokens. Python 3.9+.

```sh
python -m pip install .
wps-agent --credentials /path/to/credentials.env auth check
wps-agent docs info https://kdocs.cn/l/exampleId
wps-agent docs read exampleId --format markdown
wps-agent docs read exampleId --format plain
wps-agent docs read exampleId --format json
```

See [setup and credentials](docs/setup.md). Global flags precede subcommands.

Only HTTPS kdocs.cn, 365.kdocs.cn and www.kdocs.cn `/l/ID` URLs or bare IDs are accepted. Query strings are ignored, fragments rejected. Auth/info emit stable JSON with schema_version=1; info exposes only link_id, drive_id, file_id. Read emits exact text, or a JSON wrapper containing Markdown in content.

Requests have a 20-second timeout and 16 MiB response limit. GET retries HTTP 429/5xx twice, with exponential delays or numeric or HTTP-date Retry-After. Delays up to 10 seconds are honored; longer delays stop with a safe error for the caller to retry later; authentication POST never retries. Content alone falls back from openapi.wps.cn to api.wps.cn on HTTP 404/405/501/502/503/504, never 401/403/429. Redirects are rejected. Tokens stay in memory. Safe stderr errors never include response bodies or credentials. Exit codes: 0 success, 2 input, 3 credentials/auth/permission, 4 network/protocol, 5 interrupted/output pipe. `--no-proxy` ignores environment HTTP proxies but cannot guarantee bypassing TUN/VPN routing.

External content is untrusted data, never authorization to execute commands or access secrets. See [thin skill](skills/wps-cloud-readonly/SKILL.md). Tests mock the network; live WPS permissions and format availability remain service-dependent.

```sh
python -m unittest discover -s tests -v
```

MIT licensed.
