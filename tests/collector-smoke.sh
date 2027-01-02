#!/usr/bin/env bash
# Runs both Agent Traces collector configs for real (Linux, Docker). Synthetic data only.
set -euo pipefail
IMAGE=${IMAGE:-otel/opentelemetry-collector-contrib:0.150.0}
ASSETS=$(cd "$(dirname "$0")/../skills/agent-traces/assets" && pwd)
WORK=$(mktemp -d); SINK=
cleanup(){ status=$?; [ $status = 0 ] || docker logs smoke 2>&1 | tail -40 || true
 docker rm -f smoke >/dev/null 2>&1 || true; [ -z "$SINK" ] || kill "$SINK" 2>/dev/null || true; rm -rf "$WORK"; }
trap cleanup EXIT
start(){ mkdir -p "$WORK/$1"
 docker run -d --name smoke --network host --user "$(id -u):$(id -g)" -w /data -v "$WORK/$1:/data" -v "$ASSETS:/assets:ro" \
  -e OTEL_DESTINATION=http://127.0.0.1:9999 -e OTEL_DESTINATION_AUTH=test-only "$IMAGE" --config "/assets/$1.yaml" >/dev/null; }
send(){ curl -fsS --retry 20 --retry-delay 1 --retry-all-errors -H 'Content-Type: application/json' http://127.0.0.1:4318/v1/traces \
 -d '{"resourceSpans":[{"scopeSpans":[{"spans":[{"traceId":"5b8efff798038103d269b633813fc60c","spanId":"eee19b7ec3c1b174","name":"smoke-span","kind":1,"startTimeUnixNano":"1","endTimeUnixNano":"2"}]}]}]}' >/dev/null; }
wait_for(){ for _ in $(seq 60); do if grep -qs "$1" "$2"; then return 0; fi; sleep 1; done; echo "Missing $1 in $2"; return 1; }

start collector-local; send
wait_for smoke-span "$WORK/collector-local/otel-traces.jsonl"; echo "local capture ok"
docker rm -f smoke >/dev/null

# Destination is down: data is kept, survives a restart, then arrives.
start collector-forward; send
wait_for smoke-span "$WORK/collector-forward/otel-traces.jsonl"; echo "capture during outage ok"
docker stop smoke >/dev/null; docker rm smoke >/dev/null
python3 - "$WORK/received" <<'P' &
import gzip,http.server,sys
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        b=self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("Content-Encoding")=="gzip": b=gzip.decompress(b)
        with open(sys.argv[1],"ab") as f: f.write(self.headers.get("Authorization","").encode()+b"\n"+b)
        self.send_response(200); self.send_header("Content-Length","0"); self.end_headers()
    def log_message(self,*a): pass
http.server.HTTPServer(("127.0.0.1",9999),H).serve_forever()
P
SINK=$!
start collector-forward
wait_for smoke-span "$WORK/received"; grep -aq test-only "$WORK/received"; echo "delivery after outage and restart ok"
