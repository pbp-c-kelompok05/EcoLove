from datetime import datetime, timezone as dt_timezone
import os
from pathlib import Path
import sys

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import migrations


def _ensure_media_image(src_filename, dest_folder):
    dest_rel = f"{dest_folder}/{src_filename}"
    src_path = Path(settings.BASE_DIR) / "static" / "img" / src_filename
    if not src_path.is_file():
        return ""
    if not default_storage.exists(dest_rel):
        default_storage.save(dest_rel, ContentFile(src_path.read_bytes()))
    return dest_rel


def seed_admin_and_content(apps, schema_editor):
    if "test" in sys.argv:
        return

    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    Event = apps.get_model("events", "Event")
    Education = apps.get_model("events", "Education")

    admin_password = os.getenv("ECOLOVE_ADMIN_PASSWORD", "EcoLoveAdmin2026!")
    admin, created = User.objects.get_or_create(
        username="ecolove_admin",
        defaults={
            "email": "admin@ecolove.id",
            "password": make_password(admin_password),
            "is_superuser": True,
            "is_staff": True,
            "is_active": True,
        },
    )
    if not created:
        changed = False
        if not admin.is_superuser:
            admin.is_superuser = True
            changed = True
        if not admin.is_staff:
            admin.is_staff = True
            changed = True
        if not admin.is_active:
            admin.is_active = True
            changed = True
        if not admin.email:
            admin.email = "admin@ecolove.id"
            changed = True
        if changed:
            admin.save(update_fields=["is_superuser", "is_staff", "is_active", "email"])

    events_data = [
        {
            "title": "Weekend Clothing Swap & Mend Studio",
            "category": "reuse",
            "description": (
                "Bring up to five gently worn garments to trade with neighbors and learn "
                "basic visible mending techniques with local textile volunteers. Sewing kits, "
                "patches, and natural-fiber thread are provided free of charge."
            ),
            "starts_at": datetime(2026, 12, 13, 2, 0, tzinfo=dt_timezone.utc),  # 09:00 WIB
            "ends_at": datetime(2026, 12, 13, 6, 0, tzinfo=dt_timezone.utc),    # 13:00 WIB
            "location": "Depok Community Hub",
            "is_online": False,
            "organizer_contact": "community@ecolove.id",
            "meeting_link": "",
            "image_file": "18.jpg",
        },
        {
            "title": "Riverbank Zero-Waste Cleanup Drive",
            "category": "waste",
            "description": (
                "Join EcoLove volunteers for a morning riverside cleanup and waste audit. "
                "Recovered plastics, textiles, and e-waste will be sorted for responsible "
                "processing instead of washing downstream."
            ),
            "starts_at": datetime(2026, 12, 20, 0, 30, tzinfo=dt_timezone.utc),  # 07:30 WIB
            "ends_at": datetime(2026, 12, 20, 4, 30, tzinfo=dt_timezone.utc),    # 11:30 WIB
            "location": "Ciliwung Riverside, Jakarta",
            "is_online": False,
            "organizer_contact": "cleanup@ecolove.id",
            "meeting_link": "",
            "image_file": "19.jpg",
        },
        {
            "title": "Urban Tree Planting & Composting Day",
            "category": "community",
            "description": (
                "Help expand native urban canopy and turn household food scraps into rich "
                "soil amendments. Participants receive a starter compost guide and native "
                "seedling care sheet."
            ),
            "starts_at": datetime(2027, 1, 10, 1, 0, tzinfo=dt_timezone.utc),   # 08:00 WIB
            "ends_at": datetime(2027, 1, 10, 5, 0, tzinfo=dt_timezone.utc),     # 12:00 WIB
            "location": "UI Urban Forest, Depok",
            "is_online": False,
            "organizer_contact": "urbanforest@ecolove.id",
            "meeting_link": "",
            "image_file": "event_planting.jpg",
        },
        {
            "title": "Sustainable Living & Repair Cafe",
            "category": "lifestyle",
            "description": (
                "An interactive live workshop covering small-appliance troubleshooting, "
                "wardrobe longevity, and circular buying habits that keep hard-to-recycle "
                "items out of landfills."
            ),
            "starts_at": datetime(2027, 1, 24, 12, 0, tzinfo=dt_timezone.utc),  # 19:00 WIB
            "ends_at": datetime(2027, 1, 24, 13, 30, tzinfo=dt_timezone.utc),   # 20:30 WIB
            "location": "Zoom Community Session",
            "is_online": True,
            "organizer_contact": "repaircafe@ecolove.id",
            "meeting_link": "https://zoom.us/j/ecolove-repair",
            "image_file": "20.jpg",
        },
    ]

    for item in events_data:
        img_rel = _ensure_media_image(item["image_file"], "event_images")
        Event.objects.get_or_create(
            title=item["title"],
            defaults={
                "category": item["category"],
                "description": item["description"],
                "starts_at": item["starts_at"],
                "ends_at": item["ends_at"],
                "location": item["location"],
                "is_online": item["is_online"],
                "organizer_contact": item["organizer_contact"],
                "meeting_link": item["meeting_link"],
                "image": img_rel,
                "creator": admin,
            },
        )

    education_data = [
        {
            "title": "How to Give Hard-to-Recycle Items a Second Life",
            "category": "reuse",
            "summary": (
                "Why textiles, small electronics, and solid furniture rarely make it through "
                "municipal recycling—and how community resale keeps them useful."
            ),
            "body": (
                "Standard curbside bins struggle with blended fabrics, mixed-material furniture, "
                "and aging electronics. Before discarding these items, inspect whether simple "
                "cleaning, a firmware reset, or passing them along via EcoLove Marketplace can "
                "extend their lifespan by years.\n\n"
                "Reusing intact goods saves both manufacturing energy and landfill space while "
                "helping neighbors access quality everyday items sustainably."
            ),
            "image_file": "21.jpg",
        },
        {
            "title": "7-Day Zero-Waste Challenge for Busy Students",
            "category": "waste",
            "summary": (
                "Practical daily swaps—from reusable tumblers to smarter food storage—that cut "
                "single-use packaging without overhauling your schedule."
            ),
            "body": (
                "Sustainable habits stick best when they fit your daily campus routine. Start with "
                "one change per day: carry a refillable bottle on Monday, pack snacks in glass jars "
                "on Tuesday, audit single-use plastics by midweek, and share surplus supplies with "
                "friends by Sunday.\n\n"
                "Small, repeatable choices compound quickly across an entire student community."
            ),
            "image_file": "11.jpg",
        },
        {
            "title": "Simple Repairs That Double Your Wardrobe Lifespan",
            "category": "lifestyle",
            "summary": (
                "Learn five low-cost clothing care habits—cold washing, air drying, button "
                "reinforcement, and denim patching—to keep favorites looking sharp."
            ),
            "body": (
                "Extending a garment's active life by just nine months reduces its carbon and water "
                "footprint dramatically. Wash denim less frequently in cold water, air-dry knitwear "
                "flat, and fix loose seams early before small snags turn into tears.\n\n"
                "When your style evolves, clean preloved pieces can easily find a new home on "
                "EcoLove Marketplace or a weekend clothing swap."
            ),
            "image_file": "12.jpg",
        },
        {
            "title": "Building a Circular Campus: Donate, Swap, and Share",
            "category": "community",
            "summary": (
                "A step-by-step playbook for organizing dorm move-out swaps, repair pop-ups, "
                "and neighborhood donation drives with EcoLove Events."
            ),
            "body": (
                "End-of-semester move-outs often generate tons of discarded desks, lamps, and "
                "wearable clothes. By coordinating a local swap event early and listing surplus "
                "goods online, student groups can turn seasonal waste into shared community value.\n\n"
                "Pair donation drop-offs with repair tables so mildly worn gear is restored right "
                "before changing hands."
            ),
            "image_file": "13.jpg",
        },
    ]

    for article in education_data:
        img_rel = _ensure_media_image(article["image_file"], "education_images")
        Education.objects.get_or_create(
            title=article["title"],
            defaults={
                "category": article["category"],
                "summary": article["summary"],
                "body": article["body"],
                "image": img_rel,
                "author": admin,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0004_eventcomment_image"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(seed_admin_and_content, migrations.RunPython.noop),
    ]
