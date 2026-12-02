"""
Generates high-resolution application icon (.ico and .png) with professional Adobe Stock Pro brand.
Navy & vibrant blue gradient with super-resolution spark icon.
"""

import os
from PIL import Image, ImageDraw

def create_app_icon():
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    base_img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base_img)

    # Draw rounded rectangle background with Navy-to-Blue feel
    # Radius = 48
    draw.rounded_rectangle([8, 8, 248, 248], radius=48, fill=(25, 41, 87, 255), outline=(73, 105, 232, 255), width=4)

    # Draw Inner Accent Glow
    draw.rounded_rectangle([20, 20, 236, 236], radius=40, outline=(130, 120, 233, 180), width=3)

    # Draw stylized central AI 4x diamond / star symbol
    cx, cy = 128, 128
    # Center diamond
    points = [
        (cx, cy - 64),
        (cx + 48, cy),
        (cx, cy + 64),
        (cx - 48, cy)
    ]
    draw.polygon(points, fill=(73, 105, 232, 255), outline=(255, 255, 255, 255))

    # Inner bright star
    inner_star = [
        (cx, cy - 36),
        (cx + 26, cy),
        (cx, cy + 36),
        (cx - 26, cy)
    ]
    draw.polygon(inner_star, fill=(255, 255, 255, 255))

    # Spark dots
    draw.ellipse([cx - 72, cy - 72, cx - 60, cy - 60], fill=(0, 173, 131, 255))
    draw.ellipse([cx + 60, cy - 60, cx + 72, cy - 48], fill=(130, 120, 233, 255))
    draw.ellipse([cx + 56, cy + 56, cx + 68, cy + 68], fill=(0, 173, 131, 255))

    os.makedirs("assets", exist_ok=True)
    os.makedirs("desktop_host", exist_ok=True)

    png_path = "assets/app_icon.png"
    ico_path = "desktop_host/icon.ico"

    base_img.save(png_path, "PNG")
    base_img.save(ico_path, format="ICO", sizes=sizes)
    print(f"Generated icons: {png_path} and {ico_path}")

if __name__ == "__main__":
    create_app_icon()
