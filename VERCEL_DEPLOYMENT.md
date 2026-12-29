# Vercel deployment scope

This repository contains two parts:

- The Python prototype (`roadsense_pipeline.py`, `roadsense_core.py`, and `roadsense_store.py`) is intended for your laptop or edge computer. It needs the local model weights and a persistent event store.
- The Vercel deployment is a static project page and sample map. It demonstrates the concept publicly, but it does not run YOLO, accept live hardware events, keep SQLite state, send official notifications, or control a vehicle.

The Vercel build is explicitly limited to `index.html` and `sample-risk-map.html` in `vercel.json`. This keeps model weights and other Python files out of the public static deployment.

The sample risk map is built from hand-entered demo records. Replace its data with verified project observations before describing it as a live map.

