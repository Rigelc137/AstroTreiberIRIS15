# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An ASCOM Alpaca **Camera** driver (Python, Falcon/WSGI) for the Photometrics Iris 15 (GSENSE5130, 16-bit), built on the AlpycaDevice SDK template by Bob Denny. The upstream SDK lives in the sibling working directory `c:\AstroProjekt\AlpycaDevice` (`device/` = reference Rotator sample, `templates/camera.py` = original Camera skeleton, `templates/AlpacaDeviceAPI_*.json` = API spec). Compare against it when changing the boilerplate modules.

Code comments, log/print messages and user-facing error strings are in German; keep that style.

## Running

Uses the local venv `.venv` (Python 3.12, not in git; recreate with `pip install -r requirements.txt`) with falcon, waitress, numpy, toml, tifffile and `pyvcam`. `pyvcam` needs the Photometrics PVCAM runtime/SDK installed on the machine and, for anything beyond import, a connected camera.

```powershell
.venv\Scripts\python app.py      # starts the Alpaca server (port 5555 per config.toml, discovery on UDP 32227)
```

For everyday use, `start_treiber.bat` (double-click, or the user's desktop shortcut "Iris 15 Treiber") does the same from the script folder and keeps the console open after exit. Stop with Ctrl+C, not the window's X, so `finally` closes the camera and PVCAM.

There is no test framework, linter or build step. The `*_test.py`, `test_*.py`, `camera_info.py`, `camera_capabilities.py` and `camera_capture.py` files are standalone hardware scripts run directly (e.g. `.venv\Scripts\python backend_async_test.py`); they talk to the real camera via PVCAM, not to the HTTP server. Protocol compliance is checked externally with ASCOM ConformU against the running server. Expected result (2026-12-15): 0 errors, 40 issues, all "Unable to set BinX/BinY to 3". This is accepted: PVCAM only offers binning 1, 2, 4 (MaxBin 4), so ConformU's probe of bin 3 gets the correct InvalidValue rejection. Any other issue is a regression. NumX/NumY/StartX/StartY setters only store values; StartExposure validates them against the sensor (InvalidValue if outside); the backend's `_apply_roi()` then calls pyvcam `reset_rois()`, re-applies `cam.binning` (pyvcam keeps binning per ROI object, the default ROI can carry a stale value) and `set_roi()` in unbinned sensor pixels. `open()` resets binning, frame, start and last-exposure state on every connect.

Logs go to rotating `alpyca.log*` files in the working directory (stdout logging off by default, see `config.toml`). Note the backend itself uses `print()` for its diagnostics, so those appear on the console, not in the log.

## Architecture

Request flow: `app.py` → Falcon route → responder class in `camera.py` → `Iris15` backend instance → `pyvcam`.

- **`app.py`** – startup. `init_routes()` auto-routes *every class defined in `camera.py`* (except `IntEnum` subclasses) to `/api/v1/camera/{devnum}/<classname lowercased>`. So the class name *is* the Alpaca endpoint name; any non-responder helper class added to `camera.py` would also get routed (hence metadata/enums are excluded or must be). Also registers management/setup routes and starts `DiscoveryResponder`. Serves via `waitress.serve(..., threads=1)` (replaced `wsgiref`, which closed every connection and made NINA's parallel requests fail randomly with 10053/"response ended prematurely"); `threads=1` keeps responders strictly sequential. Ctrl+C returns from `serve()` and the `finally` closes the camera.
- **`camera.py`** – one Falcon responder class per Alpaca Camera member, each decorated with `@before(PreProcessRequest(maxdev))`. Responders guard with `camera_device.cam is None or not camera_device.cam.is_open` → `NotConnectedException`, wrap backend errors in `DriverException(0x500, ...)`, and return `PropertyResponse(...).json` (properties) or `MethodResponse(...).json` (methods/PUTs). Many members are still template stubs returning `NotImplementedException`. `CameraMetadata` holds name/UUID/interface version used by `management.py`. `create_imagebytes_response()` implements the binary `application/imagebytes` format for `imagearray` (transposes PVCAM's (Y,X) to Alpaca's (X,Y), UInt16); JSON fallback otherwise.
- **`camera_backend_async.py`** – the active hardware backend (`Iris15`), a module-level singleton created at import of `camera.py`. `open()`/`close()` wrap `pvc.init_pvcam()`/`uninit_pvcam()`. `start_exposure()` spawns a daemon thread that does `start_seq` → `poll_frame` → `finish`, setting `last_image`/`image_ready`/`exposure_error` under an `RLock`. `check_image_ready()` re-raises a stored thread error (used by `imagearray`); `imageready` just returns `image_ready and no error`, `camerastate` returns 5 on error, 2 while exposing, else 0. `abort_exposure()` is a *soft* abort: it only sets `abort_requested` and returns immediately; the exposure runs to its end in the background and the frame is discarded. Reason (measured with `diagnose_abort.py`): on the Iris 15 both `cam.finish()` and `pvc.abort()` block until the exposure ends while holding the GIL, so never call them to abort. `camerastate` stays 2 during the run-out; `start_exposure()` waits if ≤3 s remain (`SHORT_WAIT_S`), otherwise raises a clear error; `close()` waits (join, GIL free) for the run-out before closing PVCAM. `Connected=False`/`Disconnect` call `disconnect_async()` instead: with an exposure running it sets `disconnecting`, returns at once and a background thread runs `close()` after the run-out (`connected` reads False and `connecting` True meanwhile, `start_exposure()` refuses, `open()` waits for that thread only if ≤`SHORT_WAIT_S` of the exposure remain, otherwise it fails at once with a clear message, so the single waitress thread never blocks for long). `close()` itself stays blocking and is used on server shutdown. The thread records `last_exposure_start` (UTC) / `last_exposure_duration` for the LastExposure* properties. `config.toml` binds to `127.0.0.1` (single NINA entry; use `''` for network access). Exposure duration is limited to (0, `exposure_max`], read once from PVCAM (`PARAM_EXPOSURE_TIME` max, ms) in `open()`, capped at 3600 s, falling back to 20 s (on this Iris 15 PVCAM reports exactly 20 s max in both available resolutions, ms and µs; checked with a since-deleted diagnostic script); dark frames (`Light=false`) are rejected. Never call PVCAM (`get_param`/`set_param`, e.g. `cam.gain`) from an HTTP responder while an exposure runs: `pvc.get_param` holds the GIL and blocks until the exposure ends, freezing the single-threaded server and making `poll_frame` fail with "Acquisition not active".
- **`shr.py`, `exceptions.py`, `config.py`, `log.py`, `discovery.py`, `management.py`, `setup.py`** – SDK boilerplate (response classes, Alpaca error codes, TOML config, logging, UDP discovery, management API, HTML setup pages). `config.py` loads `config.toml` from the script directory and optionally overrides from `/alpyca/config.toml`; its `[device]` keys are Rotator leftovers and not present in this `config.toml`.

## Old files

Old backups, the synchronous backend `camera_backend.py`, `rotatordevice.py` and the original camera template were deleted on 2026-12-15 (still in git history before that date's cleanup commit). The template originals also remain in `c:\AstroProjekt\AlpycaDevice`.

`.venv/`, `__pycache__/`, `alpyca.log*` and `nina.png` are git-ignored. Caution: after a commit that untracks files, don't `git checkout` back to a commit that still tracks them; checkout silently overwrites ignored files.
