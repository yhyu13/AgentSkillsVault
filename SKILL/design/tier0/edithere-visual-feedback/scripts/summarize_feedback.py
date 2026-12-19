"""Print a local review index for current EditHere exports."""

import argparse
import json
import math
import sys
from pathlib import Path

IMAGE = "feedback-minimal-4"
VIDEO = "video-feedback-1"
GROUP = "image-set-feedback-1"


def object_value(item, label):
    if not isinstance(item, dict):
        raise ValueError(f"{label} must be an object")
    return item


def list_value(item, label):
    if not isinstance(item, list):
        raise ValueError(f"{label} must be an array")
    return item


def same_directory_name(value):
    if not isinstance(value, str) or not value or value.strip() != value:
        return None
    if any(char in value for char in "/\\:") or any(ord(char) < 32 for char in value):
        return None
    if Path(value).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}:
        return value
    return None


def file_hints(value, keys):
    hints = {}
    issues = []
    for key in keys:
        if key not in value or value[key] in (None, ""):
            continue
        name = same_directory_name(value[key])
        if name:
            hints[key] = name
        else:
            issues.append(f"{key}: expected a same-directory image filename")
    if issues:
        hints["fileIssues"] = issues
    return hints


def image_hint(image):
    if not isinstance(image, dict):
        return {"mode": "unavailable"}
    # Embedded bytes and paths outside the image directory stay out of the index.
    hint = {key: image[key] for key in ("mode", "width", "height", "devicePixelRatio", "sha256") if key in image}
    keys = ("file", "preview") if image.get("mode") == "file" else ("preview",)
    return {**hint, **file_hints(image, keys)}


def review_object(raw):
    obj = object_value(raw, "annotation object")
    annotations = list_value(obj.get("annotations", []), "annotations")
    record = {key: obj[key] for key in ("id", "kind", "source", "point", "movement") if key in obj}
    record["annotations"] = [
        {key: item[key] for key in ("number", "text") if key in item}
        for item in (object_value(entry, "annotation") for entry in annotations)
    ]
    if "children" in obj:
        record["children"] = [review_object(child) for child in list_value(obj["children"], "children")]
    return record


def image_feedback(raw, allow_manual=False):
    payload = object_value(raw, "image feedback")
    version = payload.get("schemaVersion")
    if version != IMAGE:
        if allow_manual and version in {"feedback-minimal-2", "feedback-minimal-3"}:
            return {"feedbackVersion": version, "manualRead": True}
        if allow_manual and "schemaVersion" not in payload and isinstance(payload.get("objects"), list):
            return {"feedbackVersion": "feedback-minimal-1", "manualRead": True}
        raise ValueError("Image payload is not feedback-minimal-4. Consult the format guide.")
    objects = list_value(payload.get("objects"), "objects")
    return {
        "image": image_hint(payload.get("image")),
        "annotationSpace": payload.get("annotationSpace"),
        "objects": [review_object(obj) for obj in objects],
    }


def frame_summary(raw):
    frame = object_value(raw, "video frame")
    timestamp = frame.get("timestampMs")
    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)) or not math.isfinite(timestamp) or timestamp < 0:
        raise ValueError("Frame timestampMs must be a finite nonnegative number")
    result = {key: frame[key] for key in ("id", "timestampMs", "timestampUs") if key in frame}
    return {**result, **file_hints(frame, ("imageFile",)), **image_feedback(frame["feedback"], allow_manual=True)}


def page_summary(raw):
    page = object_value(raw, "annotated page")
    result = {key: page[key] for key in ("id", "name", "index", "width", "height") if key in page}
    return {
        **result,
        **file_hints(page, ("imageFile", "annotatedImage")),
        **image_feedback(page["feedback"], allow_manual=True),
    }


def page_index_row(raw):
    item = object_value(raw, "page index entry")
    return {key: item[key] for key in ("id", "name", "index", "width", "height", "annotated") if key in item}


def summary(raw):
    payload = object_value(raw, "feedback")
    version = payload.get("schemaVersion")
    if version == IMAGE:
        return {"schemaVersion": version, **image_feedback(payload)}
    if version == VIDEO:
        frames = list_value(payload.get("frames"), "frames")
        return {"schemaVersion": version, "frames": [frame_summary(frame) for frame in frames]}
    if version == GROUP:
        pages = list_value(payload.get("pages"), "pages")
        page_index = list_value(payload.get("pageIndex"), "pageIndex")
        return {
            "schemaVersion": version,
            "pageIndex": [page_index_row(item) for item in page_index],
            "groupNotes": payload.get("groupNotes", []),
            "pages": [page_summary(page) for page in pages],
        }
    raise ValueError(f"Unsupported schemaVersion {version!r}. Consult the format guide.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feedback", type=Path)
    args = parser.parse_args()
    try:
        with args.feedback.open(encoding="utf-8-sig") as source:
            payload = json.load(source)
        print(json.dumps(summary(payload), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, RecursionError) as error:
        print(f"EditHere feedback: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
