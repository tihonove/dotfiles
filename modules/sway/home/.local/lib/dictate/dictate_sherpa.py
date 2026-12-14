"""Один заход диктовки на sherpa-onnx (запускается из ~/.local/bin/dictate start).
Пишет микрофон через parecord и одновременно грузит модель; по SIGUSR1 —
распознать и напечатать, по SIGUSR2 — то же плюс Enter. Потом выходит.
Окружение и модель — в ~/.local/share/dictate, ставит modules/sway/dictate-setup."""
import os, signal, subprocess, threading, time, wave
from pathlib import Path

import numpy as np
import sherpa_onnx as so

DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "dictate"
MODEL = Path(os.environ.get("DICTATE_SHERPA_MODEL",
             DATA / "models/sherpa-onnx-nemo-transducer-punct-giga-am-v4-ru-en-2026-11-28"))
RUN = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "dictate"
NID = RUN / "notify.id"
SR = 16000


def notify(timeout, text):
    nid = NID.read_text().strip() if NID.exists() else "0"
    r = subprocess.run(["dunstify", "-a", "dictate", "-t", str(timeout), "-r", nid or "0", "-p", text],
                       capture_output=True, text=True)
    NID.write_text(r.stdout)


def main():
    rec = subprocess.Popen(["parecord", "--raw", "--channels=1", f"--rate={SR}", "--format=s16le"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    # блокировать после запуска parecord: маска наследуется детьми, и он не умрёт по SIGTERM
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGUSR1, signal.SIGUSR2, signal.SIGTERM})
    buf = bytearray()
    reader = threading.Thread(target=lambda: [buf.extend(c) for c in iter(lambda: rec.stdout.read(3200), b"")])
    reader.start()
    notify(0, "🎙 Говори…")

    d = MODEL
    recognizer = so.OfflineRecognizer.from_transducer(
        encoder=str(next(d.glob("encoder*.onnx"))), decoder=str(next(d.glob("decoder*.onnx"))),
        joiner=str(next(d.glob("joiner*.onnx"))), tokens=str(d / "tokens.txt"),
        model_type="nemo_transducer", num_threads=4)

    sig = signal.sigwait({signal.SIGUSR1, signal.SIGUSR2, signal.SIGTERM})
    rec.terminate(); reader.join()
    if sig == signal.SIGTERM:
        notify(1, " "); return
    ms = len(buf) // 32
    if ms < 400:
        notify(1000, "🎙 Слишком коротко"); return

    t = time.time()
    s = recognizer.create_stream()
    s.accept_waveform(SR, np.frombuffer(bytes(buf), dtype=np.int16).astype(np.float32) / 32768)
    recognizer.decode_stream(s)
    text = " ".join(s.result.text.split())
    took = int((time.time() - t) * 1000)

    with open(RUN / "history.log", "a") as f:
        f.write(f"[{MODEL.name[:40]}] audio={ms}ms took={took}ms text={text}\n")
    if os.environ.get("DICTATE_KEEP", "1") == "1":
        k = DATA / "recordings" / time.strftime("%Y%m%d-%H%M%S")
        k.parent.mkdir(exist_ok=True)
        with wave.open(f"{k}.wav", "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(buf))
        Path(f"{k}.giga.txt").write_text(text + "\n")

    if not text:
        notify(1500, "🎙 Ничего не распознал"); return
    notify(1, " ")
    if os.environ.get("DICTATE_DRY"):
        print(text); return
    if sig == signal.SIGUSR2:
        subprocess.run(["wtype", "--", text]); subprocess.run(["wtype", "-k", "Return"])
    else:
        subprocess.run(["wtype", "--", text + " "])


if __name__ == "__main__":
    main()
