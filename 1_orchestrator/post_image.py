#!/usr/bin/env python3
"""
Postet ein einzelnes Bild (z.B. Meme) auf Instagram.

Verwendung:
  python post_image.py --image output/memes/meme.jpg --caption "Text #hashtag"
  python post_image.py --image output/memes/meme.jpg --caption "..." --dry-run
"""

import argparse
import sys
import time
from pathlib import Path

import cloudinary.api
import cloudinary.uploader
import requests

from instagram_poster import InstagramPoster, load_config, logger

GRAPH = "https://graph.instagram.com/v18.0"


def post_image(poster: InstagramPoster, image_url: str, caption: str) -> str | None:
    resp = requests.post(
        f"{GRAPH}/{poster.recipient_id}/media",
        json={"access_token": poster.access_token, "image_url": image_url, "caption": caption},
        timeout=30,
    )
    if resp.status_code != 200:
        logger.error(f"[-] Container-Fehler {resp.status_code}: {resp.text[:300]}")
        return None
    creation_id = resp.json().get("id")
    logger.info(f"[+] Container ID: {creation_id}")

    for attempt in range(12):
        status = requests.get(
            f"{GRAPH}/{creation_id}",
            params={"fields": "status_code", "access_token": poster.access_token},
            timeout=30,
        ).json().get("status_code")
        logger.info(f"[*] Status: {status} ({attempt + 1}/12)")
        if status == "FINISHED":
            break
        if status == "ERROR":
            logger.error("[-] Instagram konnte das Bild nicht verarbeiten")
            return None
        time.sleep(5)

    pub = requests.post(
        f"{GRAPH}/{poster.recipient_id}/media_publish",
        json={"access_token": poster.access_token, "creation_id": creation_id},
        timeout=30,
    )
    if pub.status_code != 200:
        logger.error(f"[-] Publish-Fehler {pub.status_code}: {pub.text[:300]}")
        return None
    return pub.json().get("id")


def main():
    parser = argparse.ArgumentParser(description="Einzelbild auf Instagram posten")
    parser.add_argument("--image", required=True)
    parser.add_argument("--caption", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    image = Path(args.image)
    if not image.exists():
        logger.error(f"[-] Bild nicht gefunden: {image}")
        sys.exit(1)

    poster = InstagramPoster(load_config())
    if args.dry_run:
        logger.info(f"[DRY-RUN] Würde posten: {image.name}\n{args.caption}")
        return

    result = cloudinary.uploader.upload(
        str(image), resource_type="image", folder="stereotypen_bilder",
        public_id=image.stem, overwrite=True,
    )
    image_url, public_id = result["secure_url"], result["public_id"]
    logger.info(f"[+] Cloudinary: {image_url}")

    post_id = post_image(poster, image_url, args.caption)
    try:
        cloudinary.api.delete_resources([public_id], resource_type="image")
    except Exception as e:
        logger.warning(f"[!] Cloudinary-Löschung fehlgeschlagen: {e}")

    if not post_id:
        sys.exit(1)
    logger.info(f"[SUCCESS] Bild gepostet | Post-ID: {post_id}")


if __name__ == "__main__":
    main()
