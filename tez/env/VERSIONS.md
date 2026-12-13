# Sabit araç sürümleri (Ubuntu 24.04 LTS, x86_64)

Ekipteki herkes **aynı sürümleri** kullanır. Güncelleme ekipçe karar verilmeden yapılmaz.
Kendi makinende kontrol etmek için bu dosyanın sonundaki "Sürüm kontrolü" komutunu çalıştır.

## 1. Mutlaka herkeste aynı olmalı

| Bileşen | Sürüm | Nasıl sabitlendi |
|---|---|---|
| Ubuntu | **24.04 LTS** (24.04.4 veya üstü; .4 / .5 aynı sürümün güncellenmiş hâlidir, fark etmez) | — |
| PX4-Autopilot | **v1.17.0** (`d6f12ad1c4`) | `tez/pin/` + CI |
| QGroundControl | **v5.1.4 (Stable_V5.1)** (x86_64 AppImage, sha256 `1c4ac089abfaac6c6fcd75c7b477ea18da1bc3592cddca5ab1a19c1a13410e65`) | Sürüm adıyla indirilir, otomatik güncelleme yok |
| Gazebo | **Harmonic** — gz-sim 8.15.0, gz-transport 13.6.0, sdformat 14.9.0 | `apt-mark hold` (aşağıda) |
| Gazebo Classic | **kullanılmıyor** (Ubuntu 24.04'te yok) | — |
| Gazebo Python bağları | python3-gz-transport13 13.6.0, python3-gz-msgs10 10.4.0, python3-gz-sim8 8.15.0 | `apt-mark hold` |
| ARM toolchain (Pixhawk firmware) | arm-none-eabi-gcc 13.2.1 (Ubuntu paketi) | `Tools/setup/ubuntu.sh` |
| Python (laptop) | 3.12.3 + `requirements-lock.txt` (PX4 derleme paketleri: empy 3.3.4, pymavlink 2.4.50…) | `pip install --user --break-system-packages -r tez/env/requirements-lock.txt` |
| Raspberry Pi 5 işletim sistemi | **Raspberry Pi OS (64-bit) masaüstlü**, Debian 13 Trixie — imaj `2026-12-05-raspios-trixie-arm64.img.xz` (sha256 `0b5d3ac0d6119826ea196635b6a79a155ebe54fed1196519cc03093e67bd2f5a`), Python 3.13.5, çekirdek 6.18.65 (`linux-image-rpi-2712 1:6.18.65-1+rpt1`) | İmaj dosyası Imager'da "Use custom" ile yazılır (listeden seçilmez); çekirdek `apt-mark hold` (Hailo sürücüsü ona bağlı) |
| Pi / görüntü işleme Python | **`Vision` reposunda**: NumPy 2.4.6 · OpenCV 5.0.0.93 · pymavlink 2.4.50 · pyserial 3.5 · PyYAML 6.0.3 (laptop 3.12 + Pi 3.13) · picamera2 0.3.39-1 (Pi'de apt) | `Vision/requirements/*.txt`, repo içi `.venv` (`--system-site-packages`). İmaj ve `hailo-all` sisteme python3-numpy 2.2.4 ve python3-opencv 4.10 da kurar; Vision kodu venv'deki pip sürümlerini kullanır |
| Pi kamera / Hailo-8 (apt) | rpicam-apps 1.15.0-1 · libcamera0.8 0.8.0+rpt20261104-1 · **hailo-all 5.1.1**: hailort, hailort-pcie-driver ve firmware 4.23.0 · python3-hailort 4.23.0-1 (`hailo_platform`) · hailo-tappas-core 5.1.0 · rpicam-apps-hailo-postprocess 1.15.0-1 · hailo-models 1.0.0-2 | Raspberry Pi apt deposu; `apt-mark hold` (komut: `Vision/README.md` "Raspberry Pi 5") |
| mavlink-router (Pi'de ve SITL'de mesaj dağıtıcısı) | **v4** (`42529d55b6`, 2023-11-22; alt modül `mavlink_c_library_v2` `92b1a43468`) — laptop ve Pi'de aynı | Kaynaktan derlenir (`git clone --branch v4`); apt/pip paketi kullanılmaz. Komutlar aşağıda "mavlink-router"; Pi'de `Vision/pi/mavlink-router/kur.sh`. Seçim: ICD spec'i (çatı `agent-os/specs/2026-12-08-m04-m05-pi-pixhawk-icd/`, Ö17) |
| Agent OS | **v2.1.1** (`6a6495111e`) — v3 kullanılmıyor; profiller `auto-follow` (çatı) + `auto-follow-repo` (Autopilot, Vision) | Çatı repo: `kurulum.sh` → `kurulum/install-agent-os.sh` (resmi `base-install.sh` main=v3 indirir, kullanmayın) |

## 2. Aynı olması önerilir

| Bileşen | Sürüm | Not |
|---|---|---|
| GCC / CMake / Ninja | 13.3.0 / 3.28.3 / 1.11.1 | Ubuntu 24.04 paketleriyle gelir |
| PlotJuggler | **3.17.2** (x86_64 AppImage, sha256 `6d427ca15f2d937699587eec668d1583e2468bc27bab8aaaee81276ad85941df`) — 4.0 kullanılmıyor | Sürüm adıyla indirilir |
| Laptop analiz/araç Python | `analiz-requirements.txt` (pyulog 1.2.4, MAVProxy 1.8.75, pandas, matplotlib, SciPy…) | venv: `~/Desktop/Projects/Auto-Follow/.venv-tez` |
| Git | 2.43.0 | Ubuntu paketi |

## 3. Kişiden kişiye farklı olabilir (proje sonucunu etkilemez)

| Bileşen | Not |
|---|---|
| NVIDIA sürücüsü | Donanıma bağlı (referans makine: 595.91.07). NVIDIA kartı yoksa gerekmez. |
| VS Code, Claude Code | Kendi kendini günceller. |
| Linux çekirdeği | Ubuntu güncellemeleriyle değişir. |

## Gazebo paketlerini dondurmak
```bash
sudo apt-mark hold $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' \
  | awk '$1=="ii" && $2 ~ /^(gz-|libgz-|libsdformat14|python3-gz|python3-sdformat)/{print $2}')
```

## QGroundControl
```bash
mkdir -p ~/Applications && cd ~/Applications
curl -L -o QGroundControl-v5.1.4-x86_64.AppImage \
  https://github.com/mavlink/qgroundcontrol/releases/download/v5.1.4/QGroundControl-x86_64.AppImage
echo "1c4ac089abfaac6c6fcd75c7b477ea18da1bc3592cddca5ab1a19c1a13410e65  QGroundControl-v5.1.4-x86_64.AppImage" | sha256sum -c
chmod +x QGroundControl-v5.1.4-x86_64.AppImage
sudo usermod -aG dialout $USER && sudo apt remove -y modemmanager   # sonra oturumu kapat/aç
```

## Hibrit ekran kartlı laptop (Intel + NVIDIA): Gazebo'yu NVIDIA'da çalıştırmak
`prime-select query` → `on-demand` iken `~/.bashrc` sonuna:
```bash
export __NV_PRIME_RENDER_OFFLOAD=1
export __GLX_VENDOR_LIBRARY_NAME=nvidia
export __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json
```
Kontrol: `glxinfo -B | grep "OpenGL renderer"` → NVIDIA görünmeli; simülasyon açıkken `nvidia-smi`'de `gz sim -g` listelenmeli.
Oturum X11 olmalı (Ubuntu giriş ekranında "Ubuntu on Xorg").

## Geliştirme araçları (apt)
```bash
sudo apt install -y --no-install-recommends clangd valgrind python3-venv python3-dev \
  python3-gz-transport13 python3-gz-msgs10 python3-gz-sim8 picocom minicom tmux htop \
  rpi-imager v4l-utils ffmpeg gstreamer1.0-tools bear mesa-utils
sudo apt-mark hold python3-gz-transport13 python3-gz-msgs10 python3-gz-sim8
```

## mavlink-router (laptop: SITL için)
Derleme araçları (Ubuntu 24.04 paketleri): meson 1.3.2-1ubuntu1 · ninja-build 1.11.1-2 · pkg-config 1.8.1-2build1 · g++ 4:13.2.0-7ubuntu1 · git 1:2.43.0-1ubuntu7.5 · systemd 255.4-1ubuntu8.18 (Pi'deki sürümler `Vision/requirements/pi.txt`'de).
```bash
sudo apt install -y git meson ninja-build pkg-config gcc g++ systemd
git clone --branch v4 --recurse-submodules https://github.com/mavlink-router/mavlink-router.git ~/mavlink-router-v4
cd ~/mavlink-router-v4 && git rev-parse --short=10 HEAD     # 42529d55b6
meson setup build . --buildtype=release && ninja -C build && sudo ninja -C build install
```
Laptopta servis etkinleştirilmez; SITL'de elle çalıştırılır (`Vision/pi/mavlink-router/README.md`).

## Laptop analiz/araç Python ortamı (Pi kodu için `Vision` reposuna bakın)
```bash
python3 -m venv --system-site-packages ~/Desktop/Projects/Auto-Follow/.venv-tez
~/Desktop/Projects/Auto-Follow/.venv-tez/bin/pip install -r ~/Desktop/Projects/Auto-Follow/Autopilot/tez/env/analiz-requirements.txt
```

## VS Code eklentileri
```bash
for e in ms-vscode.cpptools ms-vscode.cpptools-extension-pack ms-vscode.cmake-tools twxs.cmake \
  ms-vscode.makefile-tools chiehyu.vscode-astyle dan-c-underwood.arm marus25.cortex-debug \
  editorconfig.editorconfig ms-python.python charliermarsh.ruff redhat.vscode-yaml \
  github.vscode-pull-request-github streetsidesoftware.code-spell-checker anthropic.claude-code; do
  code --install-extension $e; done
```

## Sürüm kontrolü (kendi makinende)
```bash
cd ~/Desktop/Projects/Auto-Follow/Autopilot
lsb_release -ds                                        # Ubuntu 24.04.x LTS
git describe --tags --match 'v[0-9]*' --abbrev=0       # v1.17.0
tez/pin/verify_pin.sh --worktree                       # KILIT SAGLAM (v1.17.0)
gz sim --versions                                      # 8.15.0
arm-none-eabi-gcc --version | head -1                  # 13.2.1
python3 -V                                             # 3.12.3
ls ~/Applications/                                     # QGroundControl-v5.1.4..., PlotJuggler-3.17.2...
grep ^version ~/agent-os/config.yml                    # 2.1.1
mavlink-routerd --version                              # mavlink-router version v4
```
