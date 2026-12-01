#!/bin/bash
set -e
export PATH=/usr/local/go/bin:/home/vscode/go/bin:$PATH
mkdir -p /home/vscode/go/bin

# ProjectDiscovery: recon + detect
for t in subfinder/v2/cmd/subfinder dnsx/cmd/dnsx httpx/cmd/httpx katana/cmd/katana nuclei/v3/cmd/nuclei naabu/v2/cmd/naabu alterx/cmd/alterx; do
  go install -v github.com/projectdiscovery/$t@latest || echo "FAIL: $t"
done

# Other Go tools
go install -v github.com/ffuf/ffuf/v2@latest || echo "FAIL: ffuf"
go install -v github.com/projectdiscovery/interactsh/cmd/interactsh-client@latest || echo "FAIL: interactsh-client"
go install -v github.com/tomnomnom/gf@latest || echo "FAIL: gf"
go install -v github.com/tomnomnom/anew@latest || echo "FAIL: anew"
go install -v github.com/lc/gau/v2/cmd/gau@latest || echo "FAIL: gau"

# dalfox is a Go tool, not a PyPI package, so pip can never install it
go install -v github.com/hahwul/dalfox/v2@latest || echo "FAIL: dalfox"
# sqlmap: Debian system python 3.12 is PEP 668 protected, pip refuses without a venv
python3 -m venv /home/vscode/.venvs/bounty && /home/vscode/.venvs/bounty/bin/pip install -q sqlmap && ln -sf /home/vscode/.venvs/bounty/bin/sqlmap /home/vscode/go/bin/sqlmap || echo "FAIL: sqlmap (venv)"
nuclei -update-templates || true
echo "workbench ready: $(subfinder -version 2>&1 | head -1) / $(nuclei -version 2>&1 | head -1)"
