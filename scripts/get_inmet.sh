#!/bin/sh
# Downloads INMET yearly hourly archives and keeps only the Paraná (_PR_) station files.
# Usage: sh scripts/get_inmet.sh 2019 2020 ...
set -e
mkdir -p data/raw/inmet
for y in "$@"; do
  z=/tmp/inmet_$y.zip
  [ -d data/raw/inmet/$y ] && continue
  until curl -sS -A 'Mozilla/5.0' -C - --retry 5 -o $z https://portal.inmet.gov.br/uploads/dadoshistoricos/$y.zip; do sleep 5; done
  mkdir -p data/raw/inmet/$y
  unzip -q -j -o $z '*_PR_*' -d data/raw/inmet/$y
  rm -f $z
  echo $y $(ls data/raw/inmet/$y | wc -l)
done
