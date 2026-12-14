
from pyvcam import pvc
from pyvcam.camera import Camera

print("Initialisiere PVCAM...")

try:
    pvc.init_pvcam()

    cam = next(Camera.detect_camera())
    cam.open()

    print("\n========== KAMERA ==========")
    print("Name:", cam.name)
    print("Sensorgröße:", cam.sensor_size)
    print("Seriennummer:", cam.serial_no)

    print("\n========== AUSLESUNG ==========")
    print("Readout Ports:", cam.readout_ports)
    print("Port Speed Gain:", cam.port_speed_gain_table)

    print("\n========== AUFNAHME ==========")
    print("Belichtungszeit:", cam.exp_time)
    print("Binning:", cam.binning)
    print("Gain:", cam.gain)

    print("\n========== TEMPERATUR ==========")
    try:
        print("Temperatur:", cam.temp, "°C")
    except (AttributeError, Exception) as e:
        print("Temperatur nicht verfügbar:", e)

    cam.close()

finally:
    pvc.uninit_pvcam()

print("\nDiagnose abgeschlossen.")
