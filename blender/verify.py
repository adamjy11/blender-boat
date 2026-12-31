"""Validate the encoded file, inspect motion discontinuities and emit a review sheet."""

from pathlib import Path
import subprocess as sp
import json
import statistics

root = Path(__file__).resolve().parents[1]
movie = root / "NightShift.mp4"
out = root / "_qa"
out.mkdir(exist_ok=True)
streams = json.loads(
    sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", movie])
)["streams"]
assert len(streams) == 1
s = streams[0]
for k in ["codec_name", "width", "height", "nb_frames", "duration", "pix_fmt", "avg_frame_rate"]:
    print(k, s[k])
assert (
    s["codec_name"],
    s["width"],
    s["height"],
    s["avg_frame_rate"],
    int(s["nb_frames"]),
    float(s["duration"]),
) == ("h264", 1080, 1920, "24/1", 240, 10)
raw = sp.check_output(
    [
        "ffmpeg",
        "-v",
        "error",
        "-xerror",
        "-i",
        movie,
        "-vf",
        "scale=90:160,format=gray",
        "-f",
        "rawvideo",
        "-",
    ]
)
n = 90 * 160
frames = [raw[i : i + n] for i in range(0, len(raw), n)]
assert len(frames) == len(set(frames)) == 240
for a, z in [(0, 45), (45, 88), (88, 160)]:
    diff = [
        sum(abs(u - v) for u, v in zip(x[a * 90 : z * 90], y[a * 90 : z * 90])) / (90 * (z - a))
        for x, y in zip(frames, frames[1:])
    ]
    print(
        "rows",
        a,
        z,
        "mean abs difference min/median/max",
        min(diff),
        statistics.median(diff),
        max(diff),
        "peak frame",
        2 + diff.index(max(diff)),
    )
mean = [sum(x) / n for x in frames]
print("Luma", min(mean), max(mean), "peak change", max(abs(x - y) for x, y in zip(mean, mean[1:])))
assert min(mean) > 10 and max(mean) < 140
# Shot-specific continuity checks. The wheelhouse light is constant.
for name, x0, x1, y0, y1, limit in [
    ("freeboard", 15, 74, 74, 86, 10),
    ("bridge", 56, 68, 64, 78, 15),
    ("sky", 0, 90, 0, 47, 3),
]:
    values = [
        sum(sum(d[j * 90 + x0 : j * 90 + x1]) for j in range(y0, y1)) / ((x1 - x0) * (y1 - y0))
        for d in frames
    ]
    steps = [(abs(x - y), i + 2) for i, (x, y) in enumerate(zip(values, values[1:]))]
    print(name, "maximum mean luma step and frame", max(steps))
    assert max(steps)[0] < limit, name
sp.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        movie,
        "-vf",
        r"select=eq(n\,0)+eq(n\,18)+eq(n\,36)+eq(n\,51)+eq(n\,66)+eq(n\,72)+eq(n\,108)+eq(n\,144)+eq(n\,180)+eq(n\,216)+eq(n\,234)+eq(n\,239),scale=225:400,tile=4x3:padding=3",
        "-frames:v",
        "1",
        out / "review.png",
    ],
    check=True,
)
