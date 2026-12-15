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
| Gazebo Python bağları | python3-gz-transport13 13.6.0, python3-gz-msgs10 10.4.0, python3-gz-sim8 8.15.0 (protobuf: python3-protobuf 3.21.12) | `apt-mark hold` |
| Gazebo geliştirme paketleri (simin eklentisi `tez/sim/plugins/` derlenir) | libgz-sim8-dev 8.15.0, libgz-transport13-dev 13.6.0, libgz-msgs10-dev 10.4.0, libgz-plugin2-dev 2.0.4, libgz-common5-dev 5.9.0, libgz-math7-dev 7.7.0 | `apt-mark hold` (aşağıdaki komut bunları da kapsar) |
| Qt (simin paneli) | **5.15.13** — qtbase5-dev 5.15.13+dfsg-1ubuntu1; qtdeclarative5-dev, qml-module-qtquick2, qml-module-qtquick-window2, qml-module-qtquick-layouts 5.15.13+dfsg-1ubuntu0.1; qtquickcontrols2-5-dev, qml-module-qtquick-controls2, qml-module-qtquick-templates2 5.15.13+dfsg-1; libqt5svg5 5.15.13-1 (arayüzün ikonları) | Ubuntu 24.04 paketi (Gazebo ile gelir; `libqt5svg5` gelmez, aşağıdaki geliştirme araçlarıyla kurulur); `apt-mark hold` (aşağıda) |
| ARM toolchain (Pixhawk firmware) | arm-none-eabi-gcc 13.2.1 (Ubuntu paketi) | `Tools/setup/ubuntu.sh` |
| Python (laptop) | 3.12.3 + `requirements-lock.txt` (PX4 derleme paketleri: empy 3.3.4, pymavlink 2.4.50…) | `pip install --user --break-system-packages -r tez/env/requirements-lock.txt` |
| Raspberry Pi 5 işletim sistemi | **Raspberry Pi OS (64-bit) masaüstlü**, Debian 13 Trixie — imaj `2026-12-05-raspios-trixie-arm64.img.xz` (sha256 `0b5d3ac0d6119826ea196635b6a79a155ebe54fed1196519cc03093e67bd2f5a`), Python 3.13.5, çekirdek 6.18.65 (`linux-image-rpi-2712 1:6.18.65-1+rpt1`) | İmaj dosyası Imager'da "Use custom" ile yazılır (listeden seçilmez); çekirdek `apt-mark hold` (Hailo sürücüsü ona bağlı) |
| Pi / görüntü işleme Python | **`Vision` reposunda**: NumPy 2.4.6 · OpenCV 5.0.0.93 · pymavlink 2.4.50 · pyserial 3.5 · PyYAML 6.0.3 (laptop 3.12 + Pi 3.13) · picamera2 0.3.39-1 (Pi'de apt) | `Vision/requirements/*.txt`, repo içi `.venv` (`--system-site-packages`). İmaj ve `hailo-all` sisteme python3-numpy 2.2.4 ve python3-opencv 4.10 da kurar; Vision kodu venv'deki pip sürümlerini kullanır |
| Pi kamera / Hailo-8 (apt) | rpicam-apps 1.15.0-1 · libcamera0.8 0.8.0+rpt20261104-1 · **hailo-all 5.1.1**: hailort, hailort-pcie-driver ve firmware 4.23.0 · python3-hailort 4.23.0-1 (`hailo_platform`) · hailo-tappas-core 5.1.0 · rpicam-apps-hailo-postprocess 1.15.0-1 · hailo-models 1.0.0-2 | Raspberry Pi apt deposu; `apt-mark hold` (komut: `Vision/README.md` "Raspberry Pi 5") |
| Agent OS | **v2.1.1** (`6a6495111e`) — v3 kullanılmıyor; profiller `auto-follow` (çatı) + `auto-follow-repo` (Autopilot, Vision) | Çatı repo: `kurulum.sh` → `kurulum/install-agent-os.sh` (resmi `base-install.sh` main=v3 indirir, kullanmayın) |

## 2. Aynı olması önerilir

| Bileşen | Sürüm | Not |
|---|---|---|
| GCC / CMake / Ninja | 13.3.0 / 3.28.3 / 1.11.1 | Ubuntu 24.04 paketleriyle gelir |
| PlotJuggler | **3.17.2** (x86_64 AppImage, sha256 `6d427ca15f2d937699587eec668d1583e2468bc27bab8aaaee81276ad85941df`) — 4.0 kullanılmıyor | Sürüm adıyla indirilir |
| OpenSCAD (kamera tutucusunun parametrik çizimi ve STL'si; m22 hazırlığı, simi çalıştırmak için gerekmez) | **2021.01** (x86_64 AppImage, sha256 `f758528f2cd213f773c7a105fb63bf3b45bf754b0f586fbb7c9cd653ffcd0882`; son kararlı sürüm, gecelik sürümler kullanılmıyor) | `~/Applications/`'a sürüm adıyla indirilir (`files.openscad.org`); başsız: `-o parca.stl` |
| Laptop analiz/araç Python | `analiz-requirements.txt` (MAVProxy 1.8.75, SciPy 1.18.1, pytest, ruff…); pyulog 1.2.4, pandas 3.0.6, matplotlib 3.11.2 ve NumPy 2.5.3 `requirements-lock.txt`'ten gelir (kullanıcı sitesi, venv görür) | venv: `~/Desktop/Projects/Auto-Follow/.venv-tez` |
| Git | 2.43.0 | Ubuntu paketi |
| Model dönüşümü (`.pt` → `.onnx`, laptop) | onnx **1.17.0** (`analiz-requirements.txt`) — daha yenisi protobuf 7 ister ve Gazebo Python bağlarının protobuf 3.21.12'sini gölgeler | venv: `~/Desktop/Projects/Auto-Follow/.venv-tez` |
| Zemin üretimi Python (`tez/sim/zemin_uret.py`; simi çalıştırmak için gerekmez) | NumPy 2.5.3 (`requirements-lock.txt`), Pillow 10.2.0 (python3-pil 10.2.0-1ubuntu1.5) | Sistem `python3` ile |
| Deneme kaydı ve karşılaştırma (`sim_kayit`, `ozet`, `karsilastir`; `tez/sim/kayit.py` …) | Kamera videosu (varsayılan): GStreamer'ın Python bağları **PyGObject 3.48.2** (`python3-gi` 3.48.2-1, `gir1.2-gstreamer-1.0` 1.24.2-1ubuntu0.2) ile alttaki GStreamer satırının eklentileri (`udpsrc`, `rtph264depay`, `h264parse`, `matroskamux`): QGroundControl'ün yayını yeniden kodlanmadan; ffmpeg **6.1.1** (Ubuntu paketi `ffmpeg` 7:6.1.1-3ubuntu5: `--video 720p` libx264, yan yana video), PyYAML **6.0.1** (`python3-yaml` 6.0.1-2build2: deneme kartı); pandas, matplotlib, NumPy, pyulog yukarıdaki satırdaki gibi `requirements-lock.txt`'ten | Ubuntu 24.04 paketi; venv sistem paketlerini görür |
| GStreamer (PX4'ün kamera görüntüsünü QGroundControl'e yollaması) | 1.24.2 (gstreamer1.0-tools, -plugins-good, -plugins-bad), gstreamer1.0-libav 1.24.1 | Ubuntu 24.04 paketi |

## 3. Kişiden kişiye farklı olabilir (proje sonucunu etkilemez)

| Bileşen | Not |
|---|---|
| NVIDIA sürücüsü | Donanıma bağlı (referans makine: 595.91.07). NVIDIA kartı yoksa gerekmez. |
| VS Code, Claude Code | Kendi kendini günceller. |
| Linux çekirdeği | Ubuntu güncellemeleriyle değişir. |
| Google Chrome | Yalnız `karsilastir`'ın `rapor.pdf`'i için (başsız, `rapor.html`'den basar); yoksa yalnız HTML yazılır. Kendi kendini günceller; sayılara etkisi yok. |

## Gazebo paketlerini dondurmak
```bash
sudo apt-mark hold $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' \
  | awk '$1=="ii" && $2 ~ /^(gz-|libgz-|libsdformat14|python3-gz|python3-sdformat)/{print $2}')
```

## Qt paketlerini dondurmak (simin paneli)
```bash
sudo apt-mark hold $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' \
  | awk '$1=="ii" && $2 ~ /^(libqt5|qtbase5|qtdeclarative5|qtquickcontrols2-5|qml-module-qt)/{print $2}')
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

## İki ekran kartlı laptop (ikincisi AMD): Gazebo'yu güçlü kartta çalıştırmak
`~/.bashrc` sonuna:
```bash
export DRI_PRIME=1
```
Kontrol: yeni bir terminalde `glxinfo -B | grep "OpenGL renderer"` → güçlü kartın adı görünmeli. Tek ekran kartı varsa bu satır gerekmez.

## Geliştirme araçları (apt)
```bash
sudo apt install -y --no-install-recommends clangd valgrind python3-venv python3-dev \
  python3-gz-transport13 python3-gz-msgs10 python3-gz-sim8 picocom minicom tmux htop \
  rpi-imager v4l-utils ffmpeg gstreamer1.0-tools bear mesa-utils libqt5svg5
sudo apt-mark hold python3-gz-transport13 python3-gz-msgs10 python3-gz-sim8
```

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
dpkg-query -W -f='${Version}\n' qtbase5-dev            # 5.15.13+dfsg-1ubuntu1
python3 -c "import numpy, PIL; print(numpy.__version__, PIL.__version__)"   # 2.5.3 10.2.0
ls ~/Applications/                                     # QGroundControl-v5.1.4..., PlotJuggler-3.17.2..., OpenSCAD-2021.01...
grep ^version ~/agent-os/config.yml                    # 2.1.1
```
