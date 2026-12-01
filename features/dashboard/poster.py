from io import BytesIO
from math import ceil, floor, log10
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ACCURACY_NOTE = "First relevant result for search. Exact dietary tag and allergen set for recipes."
LATENCY_NOTE = "Successful warmed local Django requests. Axis uses a logarithmic scale."
METHOD = (
    "We ran each AI feature on 12 curated, hand-labeled cases using its normal Django endpoint. "
    "For search, a match means the top-ranked gathering was relevant. For recipe suggestions, "
    "a match means both the dietary tag and the full allergen set were correct. After a warm-up "
    "request per feature, we timed one sequential request per case from dispatch to response. "
    "Median and nearest-rank p95 use successful AI responses. Failed and fallback cases count as "
    "accuracy misses. The small synthetic dataset measures performance on these cases."
)


def format_ms(value):
    return "Unavailable" if value is None else f"{value:,.1f} ms"


def make_chart(report, metric):
    image = Image.new("RGB", (1200, 480), "#f7faf9")
    draw = ImageDraw.Draw(image)
    ink, muted, teal, blue = "#18312e", "#45615b", "#146b5b", "#284f9a"
    features = report["features"]
    left, right = 335, 1130

    def text(x, y, value, size, color=ink, anchor=None):
        draw.text((x, y), value, font=ImageFont.load_default(size=size), fill=color, anchor=anchor)

    if metric == "accuracy":
        text(55, 35, "AI match accuracy", 46)
        text(55, 103, ACCURACY_NOTE, 23, muted)
        ticks = [(value / 100, f"{value}%") for value in range(0, 101, 25)]
        for index, feature in enumerate(features):
            y = 180 + index * 100
            text(55, y + 6, feature["label"], 22)
            end = left + (right - left) * feature["accuracy"] / 100
            draw.rounded_rectangle((left, y, right, y + 40), 8, fill="#e0ece8")
            if end > left:
                draw.rounded_rectangle((left, y, end, y + 40), 8, fill=teal)
            score = f"{feature['accuracy']:.1f}% ({feature['correct']}/{feature['total']})"
            if end - left >= 160:
                text(left + 10, y + 6, score, 22, "white")
            else:
                text(end + 10, y + 6, score, 22)
    else:
        text(55, 35, "AI response latency", 46)
        text(55, 103, LATENCY_NOTE, 23, muted)
        values = [feature[key] for feature in features for key in ("median_ms", "p95_ms") if feature[key] is not None]
        low = floor(log10(min(values, default=1)))
        high = max(low + 1, ceil(log10(max(values, default=1000))))
        ticks = [((power - low) / (high - low), f"{10 ** power:g}") for power in range(low, high + 1)]
        draw.ellipse((55, 426, 67, 438), fill=teal)
        text(75, 419, "Median", 21, teal)
        draw.ellipse((185, 426, 197, 438), fill=blue)
        text(205, 419, "p95", 21, blue)
        text(right, 419, "Milliseconds", 21, muted, "ra")
        for index, feature in enumerate(features):
            y = 180 + index * 100
            text(55, y + 14, feature["label"], 22)
            draw.line((left, y + 30, right, y + 30), fill="#c8dad4", width=2)
            if feature["median_ms"] is None:
                text(left + 10, y + 4, "Unavailable", 21, muted)
                continue
            for key, shift, color in (("median_ms", -9, teal), ("p95_ms", 9, blue)):
                value = feature[key]
                x = left + (right - left) * (log10(value) - low) / (high - low)
                marker_y = y + 30 + shift
                draw.ellipse((x - 6, marker_y - 6, x + 6, marker_y + 6), fill=color)
                text(x, marker_y + (-30 if shift < 0 else 9), format_ms(value), 19, color, "ma")

    axis = 367
    draw.line((left, axis, right, axis), fill="#9db9af", width=2)
    for fraction, label in ticks:
        x = left + fraction * (right - left)
        draw.line((x, axis, x, axis + 7), fill="#9db9af", width=2)
        text(x, axis + 13, label, 19, muted, "ma")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def export_poster(report, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for metric in ("accuracy", "latency"):
        (directory / f"{metric}.png").write_bytes(make_chart(report, metric))
    lines = [
        "# Evaluation & Analytics", "", METHOD, "",
        f"Run {report['generated_at']} · {report['hardware']} · {report['software']}", "",
        "| AI feature | Matches | Median | p95 | Timed | Failed / fallback |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for feature in report["features"]:
        lines.append(
            f"| {feature['label']} | {feature['correct']}/{feature['total']} ({feature['accuracy']:.1f}%) "
            f"| {format_ms(feature['median_ms'])} | {format_ms(feature['p95_ms'])} | {feature['samples']} "
            f"| {feature['failures'] - feature['fallbacks']} / {feature['fallbacks']} |"
        )
    recipe = report["features"][1]
    lines.extend([
        "",
        f"Recipe components matched on {recipe['tag_matches']}/{recipe['total']} dietary tags and "
        f"{recipe['allergens_match']}/{recipe['total']} allergen sets.",
        "",
        "![AI match accuracy](accuracy.png)",
        "",
        "![AI response latency](latency.png)",
        "",
    ])
    (directory / "summary.md").write_text("\n".join(lines), encoding="utf-8")
