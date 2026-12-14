
from camera_backend_async import Iris15

with Iris15() as camera:
    print("Verfügbare Binning-Modi:", camera.cam.binnings)

    for x, y in camera.cam.binnings:
        camera.set_binning(x, y)

        print(
            f"Gewählt: {x}x{y}, "
            f"Sensorgröße: {camera.cam.sensor_size}"
        )

print("Binning-Test abgeschlossen.")
