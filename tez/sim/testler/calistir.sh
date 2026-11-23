#!/usr/bin/env bash
# Runs the tests in the folder of this script, from any folder; arguments go to pytest (e.g. -k rota). Without the
# folder, pytest searches the whole PX4 repository and fails on files that are not these tests.
set -e

TESTS="$(dirname "$(readlink -f "$0")")"
# The Python environment of tez/env/VERSIONS.md ("Laptop analiz/araç Python ortamı"); else python3, if it has pytest
VENV="$HOME/Desktop/Projects/Auto-Follow/.venv-tez"

if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "import pytest" 2>/dev/null; then
    PYTHON="$VENV/bin/python"
elif python3 -c "import pytest" 2>/dev/null; then
    PYTHON=python3
else
    echo "HATA: pytest bulunamadı: $VENV yok ya da içinde pytest yok, python3'te de pytest yok."
    echo "tez/env/VERSIONS.md'deki \"Laptop analiz/araç Python ortamı\" adımını uygulayın:"
    echo "  python3 -m venv --system-site-packages $VENV"
    echo "  $VENV/bin/pip install -r ${TESTS%/sim/testler}/env/analiz-requirements.txt"
    echo "Sonra bu betiği yeniden çalıştırın."
    exit 1
fi
# --rootdir: else pytest takes the folder it is called from (e.g. ~) as its root, for its cache and conftest.py files
exec "$PYTHON" -m pytest --rootdir "$TESTS" "$TESTS" "$@"
