"""Extract the probe's flange path, sampled chunks, camera frames and episode events from a probe .rrd into a pickle.

Each record is (log_tick, time, value), sorted by log_tick.
"""
import pickle
import sys
import warnings
from collections import defaultdict

import rerun as rr

warnings.filterwarnings("ignore")
path, out = sys.argv[1], sys.argv[2]
rec = rr.recording.load_recording(path)
WANTED = {
    "/base/tcp/frame": ("Transform3D:translation", "tcp"),
    "/base/chunks/sampled/line": ("LineStrips3D:strips", "chunks"),
    "/events": ("TextLog:text", "events"),
    "/cameras/pov": ("EncodedImage:blob", "pov"),
    "/cameras/wrist": ("EncodedImage:blob", "wrist"),
}
data = defaultdict(list)
for chunk in rec.chunks():
    entity = str(chunk.entity_path)
    if entity not in WANTED or chunk.is_static:
        continue
    component, key = WANTED[entity]
    batch = chunk.to_record_batch()
    names = batch.schema.names
    if component not in names:
        continue
    ticks = batch.column("log_tick").to_pylist()
    times = batch.column("time").to_pylist() if "time" in names else [None] * len(ticks)
    for tick, time, value in zip(ticks, times, batch.column(component).to_pylist()):
        if value is None:
            continue
        if key in ("pov", "wrist"):
            value = bytes(value[0])
        elif key == "events":
            value = value[0]
        data[key].append((tick, time, value))
for key in data:
    data[key].sort(key=lambda r: r[0])
print({k: len(v) for k, v in data.items()}, data["events"][:2], data["tcp"][0], str(data["chunks"][0])[:200])
pickle.dump(dict(data), open(out, "wb"))
