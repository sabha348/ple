# Runbook: a local eval run in this cloud container

The machine can restart between sessions (check with `uptime`). A restart stops every background
process, Docker and the model proxy included. Files in the repo and the scratchpad survive. So start
these before every run. `S` is the scratchpad folder (`/tmp/claude-0/s/755009344206/scratchpad`).

1. **Docker:** `docker info >/dev/null 2>&1 || (setsid nohup dockerd >> $S/dockerd.log 2>&1 &)`.
   If a build fails with curl exit 60, check Docker is up first; then compare `$S/cafix/ccr.crt` with
   `/root/.ccr/ca-bundle.crt`, and re-run `$S/cafix/patch.sh <image>` if they differ.
2. **Model proxy (real model, Sybil):**
   `MODEL_PROXY_KEY=$(cat $S/proxy.key) SSL_CERT_FILE=/root/.ccr/ca-bundle.crt setsid nohup tools/model_proxy/start.sh > $S/proxy.log 2>&1 &`
   Check that a one-word chat completion on `localhost:4000` returns "OK".
3. **Free integration test first (fake model, zero tokens):** start `tools/fake_model/fake_model.py`
   (port 4001), then run
   `eval/run.py <entry> --env-file $S/fake.env --tasks <id> --no-export --out $S/fakerunN`.
   All checks in `tools/fake_model/checks.json` must say PASS. Always pass `--no-export`: fake-model output
   must never reach `artifacts/`.
4. **`kit check`** with `$S/local.env` costs a few thousand tokens.
5. **Real run:** `eval/run.py <entry> --env-file $S/local.env --tasks <id> --trials 1`. Record the result in
   `experiments.csv`.

Sybil limits: 5M input tokens per rolling 24 h; 10 requests per minute; free use ends 2027-01-01 17:00 UTC.
