# Send live telemetry from each tool

Checked against public documentation on January 2, 2027. Names change, so confirm them against the installed version. Only sessions started after setup are captured.

## 1. Start a collector

Install the contrib build of the [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/install/), then run it from a private folder outside any repository:

```sh
otelcol-contrib --config /path/to/agent-traces/assets/collector-local.yaml
```

Use `collector-forward.yaml` to also send to a hosted service. Set `OTEL_DESTINATION` and `OTEL_DESTINATION_AUTH` in the collector's environment, never in the file. Its disk queue survives outages, but a full queue drops new data; the local file is the backstop. That file grows without limit, so archive it periodically.

Both configs are tested in CI with collector 0.167.0. Older builds may call the `otlp_http` exporter `otlphttp`.

## 2. Point each tool at it

Prompt text is **on** in these examples, because comparing agents without the prompts tells you little. Prompts can contain secrets and go wherever the collector sends them. To opt out, use the switch listed under each tool. Tool details and output stay off.

**Claude Code** (shell environment, or `env` in user settings)

```sh
export CLAUDE_CODE_ENABLE_TELEMETRY=1
export CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1   # traces are beta
export OTEL_TRACES_EXPORTER=otlp
export OTEL_LOGS_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_LOG_USER_PROMPTS=1                 # responses follow this too
```

Opt out: remove `OTEL_LOG_USER_PROMPTS`. To keep prompts but not responses, add `OTEL_LOG_ASSISTANT_RESPONSES=0`. To add tool activity, set `OTEL_LOG_TOOL_DETAILS=1` and `OTEL_LOG_TOOL_CONTENT=1`. [Docs](https://code.claude.com/docs/en/monitoring-usage)

**Codex** (`~/.codex/config.toml`; merge into any existing `[otel]` table)

```toml
[otel]
log_user_prompt = true

[otel.exporter.otlp-http]
endpoint = "http://localhost:4318/v1/logs"
protocol = "binary"

[otel.trace_exporter.otlp-http]
endpoint = "http://localhost:4318/v1/traces"
protocol = "binary"

[otel.metrics_exporter.otlp-http]
endpoint = "http://localhost:4318/v1/metrics"
protocol = "binary"
```

Opt out: `log_user_prompt = false`. Each signal needs its full path. [Docs](https://developers.openai.com/codex/config-advanced)

**Gemini CLI** (`~/.gemini/settings.json`; merge into existing settings)

```json
{
  "telemetry": {
    "enabled": true,
    "target": "local",
    "otlpEndpoint": "http://localhost:4318",
    "otlpProtocol": "http",
    "logPrompts": true
  }
}
```

Opt out: `"logPrompts": false`; removing the line isn't enough, because it defaults to true. The protocol defaults to gRPC, so keep `http`. [Docs](https://google-gemini.github.io/gemini-cli/docs/cli/telemetry.html)

**Antigravity** (unofficial, untested)

The [changelog](https://antigravity.google/changelog.md) lists OpenTelemetry export, but these names were reported by a developer inspecting the CLI, and the `otlp` values are inferred from convention:

```sh
export ANTIGRAVITY_OTEL_ENABLED=true
export ANTIGRAVITY_OTEL_TRACES_EXPORTER=otlp
export ANTIGRAVITY_OTEL_LOGS_EXPORTER=otlp
export ANTIGRAVITY_OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export ANTIGRAVITY_OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

Whether prompts are included is unknown. Check the first captured session before continuing.

## 3. Cloud sessions

Cloud sessions can't reach `localhost`. They need an online, authenticated HTTPS destination. For Claude Code, set the variables in the cloud environment, allowlist the destination's domain and start a new session; exports in a setup script don't reach it. Anyone who can use the environment can read its variables, so don't put credentials there: configure authenticated export through server-managed settings. Group by `ccr.session.id`.

## 4. Verify

Send one harmless prompt per tool, then confirm `otel-traces.jsonl` grew and inspect what it contains. Export failures can be silent, so a working agent isn't evidence of working telemetry.
