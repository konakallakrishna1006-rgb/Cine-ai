# CINEAI AGENT, Phase 1
Needs Python 3.10+ and FFmpeg (`ffmpeg -version` should work).

    pip install -r requirements.txt
    uvicorn main:app --host 127.0.0.1 --port 8000

Open http://localhost:8000. The page loads React from a CDN, so it needs internet.
To try it from a phone on your own trusted Wi-Fi, use --host 0.0.0.0 and open http://<computer-ip>:8000.
There is no login, so never expose it to the internet.
Originals are kept in data/<id>/original. Re-editing a project replaces its output.mp4.
