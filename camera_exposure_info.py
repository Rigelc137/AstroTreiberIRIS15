
from pyvcam import pvc
from pyvcam.camera import Camera
import inspect

try:
    pvc.init_pvcam()
    cam = next(Camera.detect_camera())
    cam.open()

    print("\n===== IRIS 15 – BELICHTUNGSDIAGNOSE =====\n")

    print("Kamera:", cam.name)
    print("Belichtungsauflösung:", cam.exp_res)
    print("Aktuelle Belichtungszeit:", cam.exp_time)

    print("\n===== VERFÜGBARE BELICHTUNGSPARAMETER =====\n")

    for name in dir(cam):
        if any(w in name.lower() for w in
               ("exp", "time", "param", "exposure")):
            try:
                value = getattr(cam, name)
                if not callable(value):
                    print(f"{name}: {value!r}")
                else:
                    print(f"{name}: [Methode]")
            except Exception as e:
                print(f"{name}: nicht lesbar ({type(e).__name__})")

    print("\n===== KAMERAKLASSE =====\n")
    print("Quelldatei:", inspect.getsourcefile(type(cam)))

    print("\nDiagnose abgeschlossen.")

    cam.close()

finally:
    pvc.uninit_pvcam()
