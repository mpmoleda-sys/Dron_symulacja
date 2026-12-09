# Misja „nad dronem” w symulacji (Gazebo + ArduPilot SITL)

Misja z namiotem (`suas_flight_controller`: SEARCH → APPROACH → HOVER), w której celem jest drugi dron zamiast namiotu.
Cel wykrywa model YOLO wytrenowany na zdjęciach dronów (klasy: 0 = `birds`, 1 = `drone`). Wag modelu nie ma w repo:
plik trzeba wgrać jako `src/drone_detector/models/drone_bird_yolo26n.pt`. Model to YOLO26 (Ultralytics), więc obowiązuje
go licencja AGPL-3.0.

Folder `nad_dronem_tools` zawiera tylko narzędzia do symulacji i testów (ma `COLCON_IGNORE`, nie wpływa na budowanie).

## Zmiany w kodzie KNR

1. `drone_autonomy/suas_flight_controller.py` i `suas_flight_controller.launch.py`: parametr `target_height`
   (wysokość celu nad punktem startu, m). Rzut piksela na metry liczy się od wysokości **nad celem**, więc kontroler
   działa też z celem w powietrzu. Domyślnie 0: misja z namiotem działa jak wcześniej.
2. `drone_bringup/launch/suas_detect_gazebo.launch.py`: argument `input_size` (było na sztywno 1024; domyślnie nadal 1024)
   i argument `class_names`.
3. `drone_detector/yolo_detector_base.py`: parametr `class_names` z podpisami klas na podglądzie, po przecinku, np.
   `ptak,dron`. Pusty = dotychczasowe podpisy `namiot` / `czlowiek`.
4. Nowe światy w `drone_bringup/gazebo/worlds/`:
   - `drone_target.sdf`: kopia `aruco_plain.sdf`, w miejscu namiotu nieruchomy dron `x500_base` na 5 m, w (25, 0, 5);
   - `drone_chase.sdf`: cel z boku, w (25, 5, 5), większe podłoże w tle i model `chase_cam` (kamera obserwatora);
   - `drone_ground_trees.sdf`: jak `drone_chase.sdf` plus drzewa i budynek za trasą celu (test detekcji z dołu).

Uwaga: modele `tree_N` mają w `model.sdf` obrót roll 90°, a `<pose>` w `<include>` go nadpisuje. Trzeba więc podać
roll 1.5708 w pozie, inaczej drzewa leżą na boku (tak jest np. w `terrain_tent_sunset.sdf`).

## Przygotowanie (WSL2 / Linux z Dockerem i GPU NVIDIA)

Skrypty z `sh/` zakładają kontener o nazwie `knr_drone` z repo podmontowanym jako `/root/ros_ws/src`.
Przykład dla WSL2 z WSLg (na Linuksie można użyć `scripts/run_ap_gazeboo_ros.sh`, ale z nazwą kontenera `knr_drone`):

```bash
docker run -dit --name knr_drone --gpus all --device /dev/dxg \
  -v /usr/lib/wsl:/usr/lib/wsl:ro -v /mnt/wslg:/mnt/wslg -v /mnt/wslg/.X11-unix:/tmp/.X11-unix \
  -e DISPLAY=:0 -e WAYLAND_DISPLAY=wayland-0 -e XDG_RUNTIME_DIR=/mnt/wslg/runtime-dir \
  -e LD_LIBRARY_PATH=/usr/lib/wsl/lib -e MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA \
  -v "$PWD/src:/root/ros_ws/src" dierust/knr_ap_sim:latest bash
# W obrazie brakuje mostu ROS-Gazebo (potrzebny do kamery), tmux jest dla skryptow:
docker exec knr_drone bash -c "apt-get update && apt-get install -y ros-humble-ros-gzharmonic-bridge tmux"
docker exec knr_drone bash -lc "source /opt/ros/humble/setup.bash && cd /root/ros_ws && colcon build"
```

Liczby w argumentach launchy podawać z kropką (`15.0`), inaczej kontroler kończy się błędem typu parametru.

## Uruchomienie

Skrypty uruchamia się z hosta (tam, gdzie działa Docker), z folderu `src/nad_dronem_tools`.
Procesy działają w sesjach tmux w kontenerze, logi są w `/root/logs`.

### v1: cel stoi, nasz dron podlatuje i zawisa nad nim

```bash
bash sh/start_gz.sh drone_target.sdf && bash sh/start_sitl.sh && bash sh/wait_sitl.sh
bash sh/takeoff.sh 15
CONF=0.15 bash sh/start_det.sh
SAME=false bash sh/start_fc.sh 15.0 5.0 60
```

### v2: podlot z boku, zawis, pościg za lecącym celem, nagranie z dwóch kamer

```bash
bash sh/start_gz.sh drone_chase.sdf && bash sh/start_sitl.sh && bash sh/wait_sitl.sh
bash sh/takeoff.sh 15
CONF=0.10 bash sh/start_det.sh
bash sh/start_chase.sh run3 25,5,5 0.4 10      # ruch celu (rusza po 10 s zawisu nad nim) + nagrywanie
SAME=false KPVX=1.5 VMAX=2.0 KPH=0.35 LOST=6.0 bash sh/start_fc.sh 15.0 5.0 150
bash sh/stop_chase.sh run3                     # po "RUCH_KONIEC" w /root/logs/chase/run3_mv.log
docker exec knr_drone python3 /root/ros_ws/src/nad_dronem_tools/compose.py /root/logs/chase/run3 /root/logs/chase/v2.mp4
```

Cel nie lata własną fizyką: `move_target.py` przesuwa jego model po trasie (`set_pose`, w czasie symulacji).
Trasa: 10 m prosto, zawrót po łuku o promieniu 5 m, 10 m z powrotem (35,7 m). Nasz dron leci naprawdę (SITL)
i o celu wie tylko z kamery i YOLO.

### Test detekcji z dołu (jak na zdjęciach w zbiorze uczącym)

Ten sam przelot celu, bez naszego drona. Kamera na ziemi (1,5 m) jedzie z celem w odległości 9,5 m i patrzy w górę.

```bash
bash sh/start_gz.sh drone_chase.sdf          # tło: niebo (albo drone_ground_trees.sdf: drzewa i budynek)
bash sh/run_ground.sh ground1
bash sh/ground_video.sh ground1 "Z dołu: tło niebo"     # YOLO + film porównawczy + statystyki
```

`ground_compose.py` porównuje z nagraniem z góry z przebiegu `run3`.

## Wyniki (pojedyncze przebiegi)

v2, ostatnia próba. W dwóch wcześniejszych próbach ustawienia były słabsze: przy podlocie do 4 m/s cel ginął
z ukosa, a przy `lost_timeout` 3 s cel był gubiony w pościgu.
- Zawis przed ruszeniem celu: średnio 0,60 m od celu w poziomie, 10,2 m nad nim.
- Pościg (92 s): nasz dron średnio 1,17 m za celem, najwyżej 1,53 m. Kontroler ani razu nie zgubił celu.
- Po zatrzymaniu celu: 0,20 m.

Odsetek klatek, w których model wykrył drona:

| Widok | Wykrycie |
|---|---|
| z góry, cel wisi w miejscu (v1) | 70–94% |
| z góry, zawis przed ruszeniem celu (v2) | 55% |
| z góry, pościg (v2) | 36% (najdłuższe przerwy po kilka sekund) |
| z dołu, tło: niebo | 100%, bez pomyłek |
| z dołu, za dronem drzewa lub budynek | 0% (2 z 1055 klatek), 81 klatek z ramką na koronie drzewa |
| z dołu, w tym samym świecie, za dronem niebo | 69% |

Wniosek: model dobrze widzi drona tylko na tle gładkiego nieba. Z góry (tło: trawa) i z dołu na tle drzew wypada
słabo, bo w zbiorze uczącym nie było widoków z góry. Dotrenowanie na widokach z góry i na zagraconym tle powinno
pomóc. Grafika Gazebo (drzewa low-poly, szare niebo) różni się od prawdziwych zdjęć.

## Pliki

- `sh/`: start i stop symulacji, start, detektor, kontroler, nagrywanie (`start_*.sh`, `stop_*.sh`, `run_ground.sh`, `ground_video.sh`).
- `move_target.py`: ruch celu; `chase_rec.py`: kamera obserwatora i nagranie; `compose.py`: montaż v2;
  `compose_v1.py`: skrócona wersja nagrania v1.
- `ground_rec.py`, `ground_compose.py`, `ground_snap.py`, `bg_crops.py`: test z dołu.
- `stats.py`, `det_rate.py`, `contact_sheet.py`, `onboard_frames.py`, `yaw_test.py`, `gz_poses.py`, `snap_frame.py`:
  analiza i diagnostyka.
- `make_world.py`, `make_trees_world.py`: generatory światów (uruchamiane z argumentami: plik wejściowy, plik wyjściowy).
