
from pyvcam import pvc
from pyvcam.camera import Camera

try:
    print("PVCAM initialisieren...")
    pvc.init_pvcam()

    cameras = list(Camera.detect_camera())
    print("Gefundene Kameras:", len(cameras))

    cam = cameras[0]
    cam.open()

    print("Kamera:", cam.name)
    print("Sensor:", cam.sensor_size)

    print("Starte 1-Sekunden-Aufnahme...")
    cam.start_seq(
        exp_time=1000,
        num_frames=1,
        reset_frame_counter=True
    )

    print("Aufnahmemodus:", cam.check_frame_status())

    print("Warte auf Bild...")
    frame, fps, frame_count = cam.poll_frame(timeout_ms=10000)

    print("Bild empfangen!")
    print("Bildgröße:", frame["pixel_data"].shape)
    print("FPS:", fps)
    print("Frame-Anzahl:", frame_count)

    cam.finish()
    print("Aufnahme beendet.")

finally:
    try:
        cam.close()
    except:
        pass

    pvc.uninit_pvcam()
    print("PVCAM beendet.")
