from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

MODEL = "openai/clip-vit-base-patch32"
CONTEXT = (
    ("Chân dung", "a portrait photograph of one person"),
    ("Ảnh nhóm", "a group portrait photograph of several people"),
    ("Cưới", "a wedding photograph of the bride and groom"),
    ("Kỷ yếu", "a graduation portrait photograph with a graduation gown"),
    ("Lookbook", "a full body fashion editorial lookbook photo"),
    ("Khác", "a photograph without a clear human subject"),
)
SETTINGS = (
    ("Studio", "an indoor photography studio with a seamless backdrop"),
    ("Nội thất", "an indoor photograph in a furnished room"),
    ("Ngoại cảnh", "an outdoor portrait photograph"),
)
STYLES = (
    ("Tự nhiên", "a candid documentary photograph with a natural look"),
    ("Trang trọng", "a formal posed portrait photograph"),
    ("Thời trang", "a stylized fashion editorial portrait photograph"),
)


class LocalTagger:
    def __init__(self):
        import torch
        from transformers import CLIPModel, CLIPProcessor

        self.torch = torch
        self.processor = CLIPProcessor.from_pretrained(MODEL, local_files_only=True)
        self.model = CLIPModel.from_pretrained(MODEL, local_files_only=True).eval()
        self.prompts = [prompt for group in (CONTEXT, SETTINGS, STYLES) for _, prompt in group]

    def classify(self, image):
        inputs = self.processor(text=self.prompts, images=image, padding=True, return_tensors="pt")
        # CLIP ranks the labels within each set. Margins help flag ambiguous results.
        with self.torch.inference_mode():
            logits = self.model(**inputs).logits_per_image[0].tolist()
        offset = 0
        labels = []
        for options in (CONTEXT, SETTINGS, STYLES):
            scores = logits[offset:offset + len(options)]
            first, second = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:2]
            labels.append(options[first][0] if scores[first] - scores[second] >= 0.5 else "")
            offset += len(options)
        return [tag for tag in labels[:2] if tag and tag != "Khác"], labels[2]


def diagnostic_regions(gray, focus, dark, blown):
    height, width = gray.shape
    regions = []
    for kind, enabled in (("blown", blown), ("dark", dark), ("blur", focus == "Nghi mờ")):
        if not enabled:
            continue
        candidates = []
        for y in range(5):
            for x in range(5):
                tile = gray[y*height//5:(y+1)*height//5, x*width//5:(x+1)*width//5]
                if not tile.size:
                    continue
                if kind == "blur":
                    if min(tile.shape) < 5 or tile.std() < 12:
                        continue
                    local = (tile[:-2, 1:-1] + tile[2:, 1:-1] + tile[1:-1, :-2]
                             + tile[1:-1, 2:] - 4 * tile[1:-1, 1:-1])
                    sharpness = float(local.var())
                    if sharpness < 85:
                        candidates.append((-sharpness, x, y))
                    continue
                score = float((tile >= 246).mean()) if kind == "blown" else float((tile <= 32).mean())
                if score >= .35:
                    candidates.append((score, x, y))
        for _, x, y in sorted(candidates, reverse=True)[:3]:
            regions.append([kind, x/5, y/5, .2, .2])
        if not candidates:
            regions.append([kind, 0, 0, 1, 1])
    return regions


def analyze(path, tagger=None):
    from ai.anh_raw import open_rgb
    picture = open_rgb(path, (900, 900))
    gray = np.asarray(picture.convert("L"), dtype=np.float32)
    if min(gray.shape) < 3:
        raise ValueError("Ảnh quá nhỏ để phân tích.")
    core = gray[1:-1, 1:-1]
    laplacian = gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:] - 4 * core
    sharp = float(laplacian.var())
    brightness = float(gray.mean())
    shadows = float((gray <= 18).mean())
    highlights = float((gray >= 246).mean())
    focus = "Nghi mờ" if sharp < 85 else "Đạt"
    blown = highlights > 0.28
    dark = shadows > 0.40 or brightness < 48
    lighting = ("Nghi cháy sáng" if blown else "Nghi quá tối" if dark else "Ánh sáng cân bằng")
    sharp_score = min(100, sharp * 100 / 170)
    light_score = max(0, 100 - 95 * highlights - 70 * shadows - max(0, abs(brightness - 128) - 28) * 0.45)
    score = round(0.55 * sharp_score + 0.45 * light_score, 1)
    tags, style = tagger.classify(picture) if tagger else ([], "")
    return {"sharp": round(sharp, 2), "light": round(light_score, 1), "quality_score": score,
            "focus": focus, "lighting": lighting, "dark": dark, "blown": blown,
            "shadow_pct": round(shadows * 100, 1), "highlight_pct": round(highlights * 100, 1),
            "mean_brightness": round(brightness, 1),
            "regions": diagnostic_regions(gray, focus, dark, blown), "tags": tags, "style": style,
            "suggested_portfolio": focus == "Đạt" and lighting == "Ánh sáng cân bằng" and score >= 75}
