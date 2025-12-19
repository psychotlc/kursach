import os
import time
import cv2
import numpy as np
import face_recognition
from PIL import Image, ImageDraw, ImageFont

# ----------------------------
# НАСТРОЙКИ
# ----------------------------
RTSP_URL = "rtsp://192.168.137.2:554/live/0"
FPS = 1.0

REFERENCE_FOLDER = "etalon"

RUNTIME_DIR = "runtime"
SNAPSHOT_PATH = os.path.join(RUNTIME_DIR, "snapshot.jpg")
FACES_DIR = os.path.join(RUNTIME_DIR, "faces")

TOLERANCE = 0.5        # 0.45..0.6 (меньше = строже)
CROP_PAD = 0.25        # поля вокруг лица при вырезке
DRAW_ON_SNAPSHOT = True  # рисовать рамки/имя на snapshot.jpg

# чтобы не плодить 1000 файлов в секунду — можно поставить, например, 1.0
SAVE_FACE_EVERY_SEC = 0.0

FONT_CANDIDATES = [
    "./DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/tahoma.ttf",
]

# ----------------------------
# ВСПОМОГАТЕЛЬНЫЕ
# ----------------------------
def safe_name(s: str) -> str:
    bad = '<>:"/\\|?*'
    for ch in bad:
        s = s.replace(ch, "_")
    return s.strip() or "unknown"

def load_font(size=28):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except:
                pass
    return ImageFont.load_default()

def load_reference(reference_folder: str):
    names = []
    names_path = os.path.join(reference_folder, "names.txt")
    if os.path.exists(names_path):
        with open(names_path, "r", encoding="utf-8") as f:
            names = [line.strip() for line in f if line.strip()]

    encodings = []
    files = sorted([
        f for f in os.listdir(reference_folder)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    ])

    for file in files:
        img_path = os.path.join(reference_folder, file)
        img = face_recognition.load_image_file(img_path)
        faces = face_recognition.face_encodings(img)
        if faces:
            encodings.append(faces[0])
        else:
            print(f"[WARN] На эталоне нет лица: {img_path}")

    return names, encodings

def expand_box(top, right, bottom, left, w, h, pad_ratio):
    bw = right - left
    bh = bottom - top
    pad_w = int(bw * pad_ratio)
    pad_h = int(bh * pad_ratio)
    left2 = max(0, left - pad_w)
    top2 = max(0, top - pad_h)
    right2 = min(w, right + pad_w)
    bottom2 = min(h, bottom + pad_h)
    return top2, right2, bottom2, left2

# ----------------------------
# РАСПОЗНАВАНИЕ (как у тебя по логике, но стабильнее через distance)
# ----------------------------
def recognize(frame_bgr, ref_names, ref_encodings):
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    locs = face_recognition.face_locations(rgb)
    encs = face_recognition.face_encodings(rgb, locs)

    recognized = []  # список dict {name, box=(t,r,b,l)}
    for (t, r, b, l), enc in zip(locs, encs):
        if not ref_encodings:
            continue

        distances = face_recognition.face_distance(ref_encodings, enc)
        best_idx = int(np.argmin(distances))
        if distances[best_idx] <= TOLERANCE:
            name = ref_names[best_idx] if best_idx < len(ref_names) else f"ID_{best_idx}"
            recognized.append({"name": name, "box": (t, r, b, l)})

    return locs, recognized

def draw_boxes(frame_bgr, locs, recognized):
    # рисуем рамки и подписи (русский через PIL)
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(rgb)
    draw = ImageDraw.Draw(pil_img)
    font = load_font(28)

    # быстрый мап box->name для распознанных
    rec_map = {item["box"]: item["name"] for item in recognized}

    for (t, r, b, l) in locs:
        name = rec_map.get((t, r, b, l), "Не распознано")
        draw.rectangle([l, t, r, b], outline=(0, 100, 255), width=3)

        bbox = draw.textbbox((0, 0), name, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]

        x1, y1 = l, b + 6
        x2, y2 = l + tw + 16, b + th + 16
        draw.rectangle([x1, y1, x2, y2], fill=(0, 100, 255))
        draw.text((x1 + 8, y1 + 6), name, fill=(255, 255, 255), font=font)

    out_rgb = np.array(pil_img)
    return cv2.cvtColor(out_rgb, cv2.COLOR_RGB2BGR)

# ----------------------------
# MAIN
# ----------------------------
def main():
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    os.makedirs(FACES_DIR, exist_ok=True)

    ref_names, ref_encodings = load_reference(REFERENCE_FOLDER)
    print(f"[INFO] Эталонов: {len(ref_encodings)}, имён: {len(ref_names)}")

    cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        raise RuntimeError("Не удалось открыть RTSP поток")

    interval = 1.0 / FPS
    last_time = 0.0
    last_saved_by_name = {}  # name -> ts

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Кадр не получен")
            time.sleep(0.1)
            continue

        now = time.time()
        if now - last_time < interval:
            continue
        last_time = now

        # 1) распознаём
        locs, recognized = recognize(frame, ref_names, ref_encodings)

        # 2) сохраняем snapshot.jpg (перезаписывается)
        snap = draw_boxes(frame, locs, recognized) if DRAW_ON_SNAPSHOT else frame
        cv2.imwrite(SNAPSHOT_PATH, snap)

        # 3) сохраняем ТОЛЬКО распознанные лица (кропы)
        if recognized:
            h, w = frame.shape[:2]
            for item in recognized:
                name = safe_name(item["name"])

                # анти-спам по времени (опционально)
                if SAVE_FACE_EVERY_SEC > 0:
                    prev = last_saved_by_name.get(name, 0.0)
                    if now - prev < SAVE_FACE_EVERY_SEC:
                        continue
                    last_saved_by_name[name] = now

                t, r, b, l = item["box"]
                t2, r2, b2, l2 = expand_box(t, r, b, l, w, h, CROP_PAD)
                crop = frame[t2:b2, l2:r2]
                if crop.size == 0:
                    continue

                person_dir = os.path.join(FACES_DIR, name)
                os.makedirs(person_dir, exist_ok=True)

                ts = time.strftime("%Y%m%d_%H%M%S")
                ms = int((now - int(now)) * 1000)
                out_path = os.path.join(person_dir, f"{ts}_{ms}.jpg")
                cv2.imwrite(out_path, crop)

        print(f"snapshot обновлён: {SNAPSHOT_PATH}, распознано лиц: {len(recognized)}")

if __name__ == "__main__":
    main()
