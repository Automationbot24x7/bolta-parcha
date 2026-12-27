#!/bin/sh
# Official scoring of olmOCR-bench (https://github.com/allenai/olmocr) for everything read_public.py has written.
#   sh runs/score_public.sh /tmp/bench
set -e
unset PYTHONPATH PYTHONSTARTUP
ENV=/tmp/bench-env; PY=$ENV/bin/python
[ -d /tmp/olmocr-code ] || git clone -q --depth 1 https://github.com/allenai/olmocr /tmp/olmocr-code
if [ ! -x $PY ]; then
  command -v uv > /dev/null || python3 -m pip install -q uv
  uv venv -q -p 3.12 --seed $ENV
  $PY -m pip install -q "pypdf>=5.2.0" tqdm tinyhost fuzzysearch rapidfuzz sequence_align syntok playwright lxml flask wordfreq beautifulsoup4 pypdfium2 ftfy bleach markdown2 markdownify lingua-language-detector smart_open cached-path orjson boto3 httpx zstandard numpy pillow
  $PY -m playwright install --with-deps chromium > /dev/null 2>&1 || $PY -m playwright install chromium
fi
cd /tmp/olmocr-code && $PY -m olmocr.bench.benchmark --dir "$1" --skip_baseline
