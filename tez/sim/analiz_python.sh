# shellcheck shell=bash
# Sourced by the short commands that need the analysis packages (sim_kayit, sim_ozet, sim_karsilastir): sets PYTHON to the
# Python of tez/env/VERSIONS.md ("Laptop analiz/araç Python ortamı", .venv-tez) if it has them, else to python3 if
# it has them, else says how to make the environment and ends the command. REPO and the name of the command (NAME)
# are set by the command. The same environment as in tez/sim/testler/calistir.sh and sim_kare.
# shellcheck disable=SC2154  # REPO and NAME come from the command that sources this file
VENV="$HOME/Desktop/Projects/Auto-Follow/.venv-tez"
PACKAGES="import numpy, pandas, matplotlib, pyulog, yaml"

if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" -c "$PACKAGES" 2>/dev/null; then
    PYTHON="$VENV/bin/python"
elif python3 -c "$PACKAGES" 2>/dev/null; then
    PYTHON=python3
else
    echo "HATA: analiz paketleri (numpy, pandas, matplotlib, pyulog, yaml) bulunamadı: $VENV yok ya da eksik,"
    echo "python3'te de yok. tez/env/VERSIONS.md'deki \"Laptop analiz/araç Python ortamı\" adımını uygula:"
    echo "  python3 -m venv --system-site-packages $VENV"
    echo "  $VENV/bin/pip install -r $REPO/tez/env/analiz-requirements.txt"
    echo "Sonra yeniden $NAME."
    exit 1
fi
export PYTHON
