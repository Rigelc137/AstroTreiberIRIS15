
# Diagnose: Wie schnell bricht die Iris 15 eine laufende Belichtung ab?
#
# Vergleicht zwei Abbruch-Varianten von pyvcam:
#   A) cam.finish()             -> PVCAM pl_exp_finish_seq (so macht es der Treiber heute)
#   B) pvc.abort(cam.handle)    -> PVCAM pl_exp_abort(CCS_HALT)
#
# Ablauf je Variante: 10-s-Belichtung starten (wie im Treiber in einem
# eigenen Thread), nach 2 s abbrechen und messen,
#   - wie lange der Abbruch-Aufruf dauert,
#   - ob Python währenddessen weiterläuft (Herzschlag-Zähler),
#   - wann der wartende Aufnahme-Thread aufwacht.
# Danach prüft eine kurze 0,5-s-Testaufnahme, ob die Kamera wieder bereit ist.
#
# NUR bei gestopptem Alpaca-Server ausführen! Dauer: ca. 30 s.

import threading
import time

from pyvcam import pvc
from pyvcam.camera import Camera

EXPOSURE_MS = 10_000
ABORT_AFTER_S = 2.0

cam = None


def heartbeat(stop_event, counter):
    """Zählt alle 50 ms hoch. Steht der Zähler, ist Python blockiert (GIL)."""
    while not stop_event.is_set():
        counter[0] += 1
        time.sleep(0.05)


def run_variant(name, abort_function):
    print(f"\n===== Variante {name} =====")

    result = {}

    def capture():
        try:
            cam.start_seq(exp_time=EXPOSURE_MS, num_frames=1,
                          reset_frame_counter=True)
            cam.poll_frame(timeout_ms=EXPOSURE_MS + 60_000)
            result["thread"] = "Bild empfangen (NICHT abgebrochen)"
        except Exception as ex:
            result["thread"] = f"aufgewacht mit: {ex}"
        finally:
            result["thread_end"] = time.perf_counter()
            try:
                cam.finish()
            except Exception:
                pass

    thread = threading.Thread(target=capture, daemon=True)
    start = time.perf_counter()
    thread.start()
    time.sleep(ABORT_AFTER_S)

    stop = threading.Event()
    counter = [0]
    beat = threading.Thread(target=heartbeat, args=(stop, counter), daemon=True)
    beat.start()
    time.sleep(0.2)                      # Zähler kurz anlaufen lassen
    beats_before = counter[0]

    call_start = time.perf_counter()
    try:
        abort_function()
        call_result = "ok"
    except Exception as ex:
        call_result = f"Fehler: {ex}"
    call_end = time.perf_counter()

    beats_during = counter[0] - beats_before
    stop.set()

    thread.join(timeout=EXPOSURE_MS / 1000 + 70)

    call_s = call_end - call_start
    print(f"Abbruch-Aufruf:            {call_result}")
    print(f"Dauer des Aufrufs:         {call_s:.2f} s")
    print(f"Herzschlag währenddessen:  {beats_during} "
          f"(erwartet bei freiem Python: ca. {int(call_s / 0.05)})")
    print(f"Aufnahme-Thread:           {result.get('thread', 'hängt noch!')}")
    if "thread_end" in result:
        print(f"Thread fertig nach Start:  {result['thread_end'] - start:.2f} s "
              f"(Belichtung wäre {EXPOSURE_MS / 1000:.0f} s)")

    # Ist die Kamera danach wieder bereit?
    try:
        t0 = time.perf_counter()
        cam.start_seq(exp_time=500, num_frames=1, reset_frame_counter=True)
        frame, _, _ = cam.poll_frame(timeout_ms=30_000)
        cam.finish()
        print(f"Testaufnahme danach:       OK {frame['pixel_data'].shape} "
              f"in {time.perf_counter() - t0:.2f} s")
    except Exception as ex:
        print(f"Testaufnahme danach:       FEHLER: {ex}")
        try:
            cam.finish()
        except Exception:
            pass


try:
    pvc.init_pvcam()
    cam = next(Camera.detect_camera())
    cam.open()
    print("Kamera geöffnet:", cam.name)

    run_variant("A: cam.finish()", lambda: cam.finish())
    run_variant("B: pvc.abort()", lambda: pvc.abort(cam.handle))

finally:
    if cam is not None and cam.is_open:
        cam.close()
    pvc.uninit_pvcam()

print("\nDiagnose abgeschlossen.")
