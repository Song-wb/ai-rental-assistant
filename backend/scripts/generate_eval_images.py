"""Generate 6 distinct synthetic room scene images for multimodal testing and evaluation."""

from pathlib import Path
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "samples" / "images"


def _base_room(bg=(242, 238, 230), wall=(248, 245, 240), floor=(214, 198, 176)):
    img = Image.new("RGB", (640, 480), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 640, 340), fill=wall)
    draw.polygon([(0, 340), (640, 340), (640, 480), (0, 480)], fill=floor)
    draw.line((0, 340, 640, 340), fill=(180, 170, 158), width=3)
    return img, draw


def make_small_window(path: Path):
    img, draw = _base_room()
    # Tiny window high on the upper-right wall
    draw.rectangle((480, 56, 566, 136), fill=(184, 218, 232), outline=(88, 76, 66), width=4)
    draw.line((523, 56, 523, 136), fill=(88, 76, 66), width=3)
    draw.line((480, 96, 566, 96), fill=(88, 76, 66), width=3)
    # Bed outline
    draw.rectangle((60, 260, 310, 370), fill=(226, 220, 212), outline=(140, 130, 120), width=2)
    draw.text((24, 444), "Room View A - Small Window", fill=(90, 82, 74))
    img.save(path, "JPEG", quality=88)


def make_wall_stain(path: Path):
    img, draw = _base_room()
    # Visible dark water-stain / damp patch in upper-left corner
    draw.ellipse((32, 28, 168, 118), fill=(164, 152, 134))
    draw.ellipse((54, 44, 136, 96), fill=(122, 110, 94))
    draw.ellipse((78, 60, 118, 86), fill=(96, 86, 72))
    # Standard window on right
    draw.rectangle((380, 80, 560, 230), fill=(196, 224, 236), outline=(100, 90, 80), width=4)
    draw.text((24, 444), "Room View B - Corner Stain", fill=(90, 82, 74))
    img.save(path, "JPEG", quality=88)


def make_dim_room(path: Path):
    img, draw = _base_room(bg=(68, 68, 74), wall=(82, 82, 90), floor=(54, 52, 50))
    # Narrow slit window
    draw.rectangle((490, 70, 535, 210), fill=(116, 130, 146), outline=(42, 42, 46), width=4)
    # Dim furniture silhouette
    draw.rectangle((80, 250, 290, 365), fill=(64, 62, 66), outline=(40, 40, 44), width=2)
    draw.text((24, 444), "Room View C - Dim Interior", fill=(190, 190, 196))
    img.save(path, "JPEG", quality=88)


def make_empty_room(path: Path):
    img, draw = _base_room(wall=(245, 245, 243), floor=(205, 190, 170))
    # Corner seam & baseboard, completely bare room with no appliances or furniture
    draw.line((210, 0, 210, 340), fill=(212, 208, 202), width=2)
    draw.rectangle((0, 326, 640, 340), fill=(224, 220, 214))
    draw.text((24, 444), "Room View D - Empty Room", fill=(90, 82, 74))
    img.save(path, "JPEG", quality=88)


def make_bright_window(path: Path):
    img, draw = _base_room(wall=(252, 250, 246), floor=(230, 214, 188))
    # Wide floor-to-ceiling sunlit window + sunlight patch on floor
    draw.rectangle((140, 44, 540, 310), fill=(214, 240, 252), outline=(120, 112, 102), width=4)
    draw.line((340, 44, 340, 310), fill=(120, 112, 102), width=3)
    draw.polygon([(140, 340), (540, 340), (590, 460), (90, 460)], fill=(246, 236, 210))
    draw.text((24, 444), "Room View E - Bright Window", fill=(90, 82, 74))
    img.save(path, "JPEG", quality=88)


def make_narrow_corridor(path: Path):
    img = Image.new("RGB", (640, 480), (195, 190, 182))
    draw = ImageDraw.Draw(img)
    # Perspective hallway
    draw.polygon([(0, 0), (240, 120), (240, 330), (0, 480)], fill=(176, 170, 162), outline=(120, 114, 106))
    draw.polygon([(640, 0), (400, 120), (400, 330), (640, 480)], fill=(176, 170, 162), outline=(120, 114, 106))
    draw.rectangle((240, 120, 400, 330), fill=(138, 132, 126), outline=(100, 95, 90))
    draw.polygon([(240, 330), (400, 330), (640, 480), (0, 480)], fill=(150, 138, 124))
    draw.text((24, 444), "Room View F - Narrow Hallway", fill=(60, 56, 52))
    img.save(path, "JPEG", quality=88)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "small_window.jpg": make_small_window,
        "wall_stain.jpg": make_wall_stain,
        "dim_room.jpg": make_dim_room,
        "empty_room.jpg": make_empty_room,
        "bright_window.jpg": make_bright_window,
        "narrow_corridor.jpg": make_narrow_corridor,
    }
    for filename, fn in builders.items():
        target = OUT_DIR / filename
        fn(target)
        print(f"Generated {target} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
