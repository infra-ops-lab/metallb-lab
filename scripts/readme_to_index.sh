#!/usr/bin/env bash
# Turns README.md into docs/index.md for the website: image paths become relative to docs/,
# repo file links point at GitHub, and the interactive page link stays on the site.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=https://github.com/infra-ops-lab/metallb-lab/blob/main
sed -e 's#](docs/flow.html)#](flow.html)#g' \
    -e 's#](docs/#](#g' \
    -e "s#](manifests/#](${repo}/manifests/#g" \
    -e "s#](scripts/#](${repo}/scripts/#g" \
    README.md > docs/index.md
