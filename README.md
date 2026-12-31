# OpsGuard AI — captured offline walkthrough

This intentionally separate GitHub Pages branch serves a six-step captured replay of the released local **v0.4.0 FastAPI** fictional demo. It is not a hosted backend, production monitoring service, or running ML inference. The full React + FastAPI source and tested release are on the default branch and release page.

- Each replay state was captured using FastAPI's TestClient against the original server code; no session tokens, raw log text, user input or network calls ship in the page.
- To regenerate, clone the main source, install the test dependencies, and run `PYTHONPATH=src python path/to/build_walkthrough.py` from the main checkout. The script writes the HTML and replay-summary JSON next to itself.
- The navigation is a local replay; approvals/rejections on-screen are captured historical fictional test states, not newly executed commands.
- Benchmark values use the official LogHub BGL 2,000-record historical sample, with the same small-sample and annotation-reconstruction limitations as the project release.
