"""
FoodVault QR Code Smart Packaging Generator
Generates high-resolution branded QR codes pointing to public consumer/retail verification pages.
"""

import os
import qrcode
from PIL import Image

QR_DIR = os.path.join(os.path.dirname(__file__), "static", "qr_codes")


def ensure_qr_dir():
    os.makedirs(QR_DIR, exist_ok=True)


def generate_batch_qr(batch_number: str, base_url: str = "http://127.0.0.1:5000") -> str:
    """
    Generates a branded QR code for a given batch number pointing to public inspection page.
    Returns the relative path to the generated image file.
    """
    ensure_qr_dir()
    safe_batch_name = "".join(c for c in batch_number if c.isalnum() or c in ("-", "_"))
    filename = f"{safe_batch_name}.png"
    filepath = os.path.join(QR_DIR, filename)

    # Encode public batch URL
    public_target_url = f"{base_url.rstrip('/')}/public/batch/{batch_number}"

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(public_target_url)
    qr.make(fit=True)

    # FoodVault Brand Color (#104638) on Pure White
    qr_img = qr.make_image(fill_color="#104638", back_color="#FFFFFF").convert("RGB")
    qr_img.save(filepath, format="PNG")

    return f"qr_codes/{filename}"
