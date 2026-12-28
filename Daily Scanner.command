#!/bin/zsh
set -e
cd "${0:A:h}"
if curl -fsS --max-time 2 http://127.0.0.1:8517/_stcore/health >/dev/null 2>&1; then
    open http://127.0.0.1:8517
    exit 0
fi
if [[ -x .daily-env/bin/python ]]; then
    runner=(.daily-env/bin/python)
elif [[ -x .venv/bin/python ]]; then
    runner=(.venv/bin/python)
else
    runner=(uv run --locked python)
fi
(
    for attempt in {1..60}; do
        if curl -fsS --max-time 2 http://127.0.0.1:8517/_stcore/health >/dev/null 2>&1; then
            open http://127.0.0.1:8517
            break
        fi
        sleep 1
    done
) &
exec "${runner[@]}" -m streamlit run app.py --server.address=127.0.0.1 --server.port=8517 --browser.serverAddress=127.0.0.1 --server.headless=true --server.showEmailPrompt=false --browser.gatherUsageStats=false
