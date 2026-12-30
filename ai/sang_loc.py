"""Conservative duplicate screening and optional local face blendshape model."""
import hashlib
from pathlib import Path

MODEL_FILE = Path(__file__).resolve().parents[1] / "tai_nguyen" / "models" / "face_landmarker.task"

def fingerprint(path, image):
    import numpy as np
    from PIL import Image
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            digest.update(block)
    gray = image.convert("L")
    a = np.asarray(gray.resize((9,8), Image.Resampling.LANCZOS))
    b = np.asarray(gray.resize((8,9), Image.Resampling.LANCZOS))
    bits = np.concatenate(((a[:,1:] > a[:,:-1]).ravel(), (b[1:,:] > b[:-1,:]).ravel()))
    # 128-bit directional hash plus low-resolution RGB spatial comparison.
    return (digest.hexdigest(), int.from_bytes(np.packbits(bits).tobytes(),"big"),
            np.asarray(image.resize((8,8), Image.Resampling.BILINEAR), dtype=np.int16),
            image.width / image.height)

def near(a, b):
    import numpy as np
    return (max(a[3]/b[3], b[3]/a[3]) <= 1.05 and (a[1]^b[1]).bit_count() <= 10
            and float(np.abs(a[2]-b[2]).mean()) <= 20)

def group_results(entries):
    """Exact groups by SHA; near groups compare all distinct members, avoiding chains."""
    clusters = []
    by_hash = {}
    for key, name, result, fp in entries:
        if fp[0] in by_hash:
            by_hash[fp[0]].append((key,name,result,fp))
        else:
            group = [(key,name,result,fp)]
            by_hash[fp[0]] = group
    for exact in by_hash.values():
        if len(exact) > 1:
            gid = min(x[0] for x in exact)
            for _,_,r,_ in exact:
                r.update(exact_group=gid, exact_count=len(exact))
        first = exact[0][3]
        for cluster in clusters:
            if all(near(first, other[0][3]) for other in cluster):
                cluster.append(exact)
                break
        else:
            clusters.append([exact])
    for cluster in clusters:
        members = [m for exact in cluster for m in exact]
        if len(members) < 2:
            continue
        gid = min(m[0] for m in members)
        best = max(members, key=lambda x: (x[2].get("eye_status") != "closed",x[2].get("eye_status") == "open",x[2].get("focus") != "Nghi mờ",not x[2].get("dark"),not x[2].get("blown"),x[2]["quality_score"],-x[0]))
        for _,_,r,_ in members:
            r.update(similar_group=gid, similar_count=len(members), near_duplicate=len(cluster)>1,
                     preferred_photo=best[1])

def eye_label(r):
    return {"closed":"Nghi nhắm mắt", "open":"Chưa thấy dấu hiệu nhắm mắt", "unknown":"Chưa kiểm tra được mắt",
            "no_face":"Không tìm thấy khuôn mặt"}.get(r.get("eye_status"), "Chưa kiểm tra mắt")

def eye_result(detection, width, height):
    examined = 0
    closed = 0
    tiny = 0
    regions = []
    for points, shapes in zip(detection.face_landmarks, detection.face_blendshapes):
        if not points:
            tiny += 1
            continue
        x1=max(0,min(p.x for p in points)); y1=max(0,min(p.y for p in points))
        x2=min(1,max(p.x for p in points)); y2=min(1,max(p.y for p in points))
        scores = {c.category_name:c.score for c in shapes}
        if min((x2-x1)*width,(y2-y1)*height) < 70 or not {"eyeBlinkLeft","eyeBlinkRight"} <= scores.keys():
            tiny += 1
            continue
        examined += 1
        if min(scores["eyeBlinkLeft"],scores["eyeBlinkRight"]) >= .65:
            closed += 1
            regions.append(["eyes",x1,y1,x2-x1,y2-y1])
    status = "closed" if closed else "unknown" if tiny else "open" if examined else "no_face"
    if len(detection.face_landmarks) > len(detection.face_blendshapes) and not closed:
        status = "unknown"
    return {"eye_status":status,"eyes_checked":examined,"eyes_closed":closed},regions

class EyeChecker:
    def __init__(self, model=MODEL_FILE):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision
        if not Path(model).is_file():
            raise FileNotFoundError("Chưa có face_landmarker.task")
        self.mp = mp
        self.detector = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model)), running_mode=vision.RunningMode.IMAGE,
            num_faces=12, output_face_blendshapes=True))
    def check(self, image):
        import numpy as np
        picture = self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=np.ascontiguousarray(image))
        return eye_result(self.detector.detect(picture),image.width,image.height)
    def close(self):
        self.detector.close()
