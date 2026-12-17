## v1.0.1.10 — Camera Calibration Reliability and Verified Star Alignment (17 December 2026)

- Show the selected photograph’s detector-local date/time, UTC timestamp, provenance and confidence. Capture new camera-window midpoint metadata; let administrators confirm a different UTC for older photos without changing originals.
- Use zenith automatically at 90° elevation without requiring a compass bearing; hide unnecessary manual controls and retain broad unrestricted ASTAP fallback.
- Optionally preview and use existing RED detection exclusion polygons on temporary calibration images only, independent of normal detection enablement. Require explicit alignment confirmation; support a 180° zone-preview adjustment and detect zones changed during a queued job.
- Replace permissive bright-dot star counting with compact point-source geometry, stringent WCS positional residuals, sky-field distribution, shifted-sky false-match controls, and a unique image-Y orientation test. Do not draw or save unverified matches.
- Add bounded ASTAP high-detail slow-search and 1× binning retries after the original, gradient, nearby-FOV, and crop attempts. Report their actual settings and failure reasons. An unsolvable image remains a legitimate failure.
- Require eight or more robust independent full-photo matches, unambiguous orientation, usable photo time and local sky direction before Save Calibration. Crop-only and weak solutions remain provisional.
- Keep optional imported lens profiles preview-only and check recorded capture rotation against profile orientation when known. No automatic lens download or correction of original evidence.
- Preserve filtered all-pages recording cleanup, detector modes, camera ownership, Photography, Sky Maps, offline W08, services, themes, user data, configuration and the unchanged GitHub update workflow. Real full-resolution Pi+W08 acceptance is still necessary.

## v1.0.1.9 — Filtered Recording Cleanup and Camera Calibration Integrity (17 December 2026)

- Added a separate administrator-only **all matching — every page** recording deletion preview, exact eligible/protected counts, disk estimate, one confirmation and a bounded background worker with progress retained across page refresh. Existing per-page selection and the five Storage Management tabs remain unchanged.
- Added recording-only local date/time range filters (inclusive end minute), using the configured detector timezone; nonexistent/ambiguous daylight-saving times are rejected rather than silently shifted.
- Protected pinned, publicly shared, Flagged, Identified, Unresolved, modified and very recent recordings from bulk cleanup. Revalidate each snapshot against the live SQLite row inside a write transaction. Original photographs, scheduled jobs, timelapse ZIPs and unrelated media are not part of the bulk delete.
- Added optional approximation-assisted ASTAP searches from entered camera-centre bearing/elevation or explicit zenith. The original saved capture timestamp and detector location supply the initial RA/Dec hint; an unrestricted full-frame fallback remains available.
- Added a temporary central crop retry and mathematically remapped WCS pixel origin for crop solutions. Crop-only solutions are displayed as provisional, not accepted as final calibration.
- Replaced linear pixel-scale FOV estimation with a TAN-WCS angular footprint along the original photograph's midlines. Bearing/elevation and image-up calculations use the original image-centre pixel and WCS. Independent catalogue/photo matches are checked against potential image-Y conventions, and weak/unverified results cannot be saved as trusted calibration.
- Added an optional **Lens Profile & Distortion Correction** section with strict OpenCV Brown–Conrady JSON import, exact image-resolution validation and a small derived original/corrected preview. Imported profiles remain unverified and are not applied to recordings, detection or sky overlays. Automatic profile download and individual star/pattern calibration remain deferred until verified.
- Kept the existing camera pipeline, offline Sky Maps/ASTAP setup, caches and W08, themes, navigation, users, notifications, networks and existing install/repair conventions.
- Offline source/JS/shell/worker checks do not establish full ASTAP/W08 or Raspberry Pi camera acceptance. Both east-facing and zenith test photographs must be retested on real hardware before treating these changes as verified optical performance.

## v1.0.1.8 — Plate Solving Diagnostics and Wide-Field Retry (17 December 2026)

- Show meaningful ASTAP failure and star-analysis diagnostics, retained privately for seven days, instead of leaving a stale progress message.
- Try the untouched photo first, then optionally a temporary background-flattened copy and nearby FOV hints, with bounded execution and no changes to camera profiles or original files.
- Add administrator-visible per-attempt status, a disable-retries option, and a last-failed-report display after a page refresh.
- Update calibration Help and tests using two supplied night-sky photographs. Real successful ASTAP/W08 solving on the Pi remains unverified and is required for calibration acceptance.

## v1.0.1.7 — Plate-solving reliability and visual review (19 November 2026)

- Fixed ASTAP W08 official ZIP layout and added validated manual ZIP upload.
- Added photographic overlay comparison with independently verified star positions where available, clear warnings and review-before-save.
- Added approximate camera field-of-view preview on Sky Maps from a saved plate solution.
- Corrected high-detail detector analysis aspect-ratio selection.
- Optional catalogue and solver files remain outside the installer; camera and detector operations are preserved.

# Moon Cheese UAP Detector — Release History

## v1.0.1.6 — Offline Camera Plate Solving
**Date:** 19 November 2026

- Added a private **Sky Maps → Camera Calibration** page with **Take calibration photo now** (using the existing single-owner photography capture) and **Use saved photograph**.
- Optional, explicitly approved ASTAP command-line installation from the configured Debian package repository, and a separate small W08 wide-field star-index download via the existing Sky Maps Data & Updates worker. No bundled solver/index or API keys.
- Isolated plate-solving systemd worker processes saved photographs away from detector and web requests. The dashboard shows queued, running, failed and solved states.
- Successful ASTAP solutions provide celestial centre coordinates and an image WCS. With a detector location and downloaded ephemeris, Moon Cheese also estimates camera-centre bearing/elevation and image-up heading.
- Calibration is saved **only after administrator review**, independently of the existing manually selected camera rotation, bearing and camera profiles. The wide-angle lens is not assumed distortion-free; corner-accurate stream overlays remain future work.
- Includes Help, documentation, source installer and new systemd units. Current detector algorithms, media, users, notifications, cached Sky Maps and Sky Data remain unchanged.
- **Acceptance:** offline tests validate result parsing, safe file selection, queue workflow and page controls; live solver accuracy and NoIR night-image suitability require testing on the actual Raspberry Pi.

## v1.0.1.5 — Detector Diagnostics, Camera Controls and Documentation
**Date:** 18 November 2026

- Corrected camera frame-rate validation: only the active manual profile is checked, or both Day/Night profiles when sunrise/sunset switching is selected. Inactive Custom profiles keep their saved exposure/gain and no longer block unrelated changes. Failed submissions no longer carry a misleading saved banner.
- Added opt-in 640×360 / 640×480 higher-detail detector analysis and kept 320×240 as the upgrade default. Higher modes require matching recording aspect ratio; area and movement thresholds scale from the original reference size. Pi CPU and detection accuracy require real-world testing.
- Replaced raw JSON diagnostics on the settings page with named per-engine method rows, configured/measured frame rates, monitoring state, brightness, exposure and gain/ISO-equivalent readouts when supported by camera metadata.
- Added local SQLite minute-by-minute diagnostic history with seven-day retention, historical UTC-day chart and administrator-only CSV export. Old nights cannot be reconstructed from earlier overwritten diagnostic snapshots; no images are stored in history.
- Added administrator-selectable standard, balanced and detailed preview JPEG quality without altering recorded MP4s, camera exposure or the original image streams.
- Added linked ISO-*equivalent* shortcuts in camera profiles, Photography and advanced Time-lapse. Analogue gain remains the underlying control; an approximate ISO equals analogue × digital gain × 100 where metadata provides both. This is not separately calibrated hardware ISO.
- Added a Time-lapse scheduler capture-completion estimate that updates as start time and duration change, using the detector timezone and its existing DST validation. Rendering/archiving takes additional time.
- Rewrote the public README with a clear product introduction and the stable installer followed immediately by `sudo uapctl credentials`. Replaced the outdated Roadmap and cleaned up the Installation guide. Historic release details remain available in Version History.
- Preserved accounts, media, settings, cached astronomical data, camera ownership and existing network services. No aircraft integration, OBS streaming or dew-heater GPIO is enabled.
- **Acceptance:** source/syntax and isolated checks do not prove the actual high-resolution detector throughput or Picamera2 camera metadata on every Raspberry Pi; verify on reference hardware.

## v1.0.1.4 — Detection Reliability, Settings and Zone Editor
**Date:** 18 November 2026

- Moved General Motion thresholds from Camera and Recording into Detection Methods & Sensitivity. Replaced the three-choice detection dropdown with independent checkboxes for General Motion, Moving Sky Lights, MOG2 and experimental Transient/Streak. Existing selections and custom thresholds migrate without change; new engines remain off until an administrator enables them.
- Added balanced, faint and fast detection presets and per-engine/all-detector Reset defaults that do not change camera profile, frame rate or detection zones.
- Removed redundant frame confirmation for a track or transient already identified by its detector; moving sky lights now measure cumulative travel across frames instead of demanding movement every frame.
- Added live read-only administrator detector diagnostics: black/white saturation, signal brightness, per-method scores and candidate counts, recording/cooldown/schedule state and analysis speed.
- Added MOG2 adaptive background subtraction and experimental single-frame transient/streak analysis within the existing camera process. All active methods share one recorder and use saved detection zones.
- Rebuilt detection-zone drawing: single-click and Finish shape, no double-click closure, no silent point truncation, Trace Horizon, freehand, editable handles, Undo/Redo and individual-zone removal. Red exclusions alone leave all uncovered sky monitored.
- Existing camera ownership, recording formats, historical observations, user records, Sky Maps, software repair, networking and Photography remain unchanged. No dew-heater GPIO controller is activated without confirmed PoE HAT/switch hardware.
- **Validation:** offline tests and browser simulation cannot establish actual night-time detection accuracy; validate CPU load, triggers and false-positive rates on a Raspberry Pi before relying on the new methods.


## v1.0.1.3 — Sky Maps Accuracy and Usability Corrections
**Date:** 18 November 2026

- Corrected the object-search HTTP 500 caused by treating three-field deep-sky records as four-field star records. Search now returns a controlled JSON error if another server-side failure occurs.
- Rebuilt the star catalogue selection to choose the brightest stars from the **complete** downloaded catalogue instead of truncating the first 6,500 rows; fixed highlighted deep-sky object lookup.
- Introduced a star-magnitude slider (default 4.5), split constellation lines and names into independent layers, suppressed overlapping constellation labels and defaulted deep-sky symbols off for better readability.
- Separated local-sky horizon filtering from satellite positions on the world map. The Earth map now shows a representative sample from the full catalogue; a searched satellite is included regardless of its local visibility. The map explains sampling rather than claiming to show all satellites.
- Added optional whole-Earth day/night shading and civil, nautical and astronomical twilight bands, calculated from local JPL ephemeris results for the selected time; no extra online service or data is needed.
- Added distinct LIVE, SELECTED TIME and PLAYBACK indicators. Reset to Now follows the current clock; manual dates and event links remain fixed; playback and searches ignore obsolete in-flight position responses.
- Improved map API response/error handling and Help, retaining the Raspberry Pi-confirmed working Photography countdown, event-time links, detector, detection zones, downloads and service recovery from v1.0.1.2.
- **Validation note:** offline unit and browser tests are not a substitute for live Raspberry Pi Skyfield ephemeris validation or actual satellite-data acceptance; verify accuracy on the installed Pi.


## v1.0.1.2 — Sky Maps, Detection Zones and Recovery Corrections
**Released:** 17 November 2026

- Added a dedicated **Sky Maps** main menu with linked local all-sky and Earth maps, object search/highlighting, optional layers, exact date/time entry, +/-24-hour time slider, playback controls and Reset to Now.
- Added **Sky Maps → Data & Updates** with separate, collapsed-by-default sections for star names/catalogue, constellation lines/boundaries, Sun/Moon/planet ephemeris, Earth coastlines, active satellites and optional bright deep-sky objects. Download All retrieves missing datasets. Files are downloaded to persistent local storage **after installation**; no large astronomical datasets or third-party API keys ship in the package.
- Introduced a separate camera-independent download service, daily scheduled CelesTrak OMM/CSV orbital updates at the detector's configured local time, validation, caching, administrator-only download controls, provider cooldown and automatic-request halt after provider failures. Astronomical maps use only local files at runtime; predictions require appropriately dated orbital data and are not confirmed object identifications.
- Added **View sky at this event** on observation pages. New recordings store their latitude/longitude; older recordings without a location are explicitly marked as approximations using the current detector coordinates.
- Added an administrator Detection Zones editor over the last cached camera preview, with include/exclude rectangles and polygons, independent Save Zones, and masks applied to both motion and sky-light triggers. The default remains full-frame detection; saved photos and video are never cropped.
- Changed **Repair services** to an always-available, password-protected, explicitly acknowledged systemd restoration. It backs up matching or modified Moon Cheese-owned unit files, reasserts required Moon Cheese service states and restarts Moon Cheese's dashboard and detector; optional networking and unrelated applications are left untouched.
- Corrected Photography progress to retain visible preparation, exposure estimate, saving and monitoring restoration states, and to record stage-duration diagnostics. Five seconds of shutter exposure does not include camera switching or processing time.
- Added the Debian Skyfield astronomy calculation dependency on upgrade. Astronomical data and existing Pi recordings, credentials, network configuration and observation database are retained across normal upgrades.
- **Validation note:** automated isolated tests and installer/secure-extraction checks apply to the release package; real camera behaviour, initial network downloads, live Skyfield rendering and Raspberry Pi systemd service restarts still require device acceptance.



## v1.0.1.1 — 14 November 2026 (maintenance release)

- Fixed theme flash, completed themed panel colours, and introduced a compact selector for all visitors.
- Added a protected and non-disruptive Repair services action to System Health.
- Renamed Live Camera to Photography in navigation and added a manual still-exposure countdown.
- Updated Help, README and installation documentation without changing detection, networking or recording logic.

## v1.0.1 — 14 November 2026 (maintenance release)

- Corrected the administrator Delivery History page crash; retained filtering and pagination.
- Improved SMTP error explanations for authentication, TLS, connection and provider refusals, without exposing secrets.
- Added four browser-local visitor themes: default Blue, Red, Green and Cheese Yellow.
- Simplified Cloudflare Tunnel token setup guidance and documented exact permission groups, resource scopes and Error 1033 troubleshooting.
- Removed the briefly appearing software-update reload link and improved release-status consistency.
- Published administrator credential retrieval instructions prominently in the README and installer output.
- Corrected outdated Time-lapse, email/Web Push, release-status and installation documentation.
- Added a non-destructive Moon Cheese-owned systemd service inspection and manual repair helper.
- Retained existing detector, camera, recordings, networking and user-data behaviour.

# Moon Cheese UAP Detector — Release History

This page summarises the main development milestones. The application's bundled `VERSION_HISTORY.md` retains the **full, detailed version-by-version history**; earlier entries must not be replaced by this summary.

## v1.0.0 — 7 November 2026 (public stable release)

- First public stable-release package, built directly from the Raspberry Pi-tested v0.9.9.5.3 software.
- Public anonymous GitHub one-line installer now targets the latest stable release when published; the exact prerelease test path was previously proven on a clean Pi.
- Retains password-protected software Update/Repair, full-resolution photos, detector, Scheduled Video, Time-lapse Studio, About page and comprehensive Help/Version History.
- Matching full corresponding GPLv3 source and third-party notices prepared for a tag on the updated Code branch.
- No detector, network, camera or user-data migration changes; correct-password v1.0.0 stable-channel repair subsequently passed on a Raspberry Pi.

## v0.9.9.5.3 — 7 November 2026 (development prerelease)

- Added verification of the signed-in administrator's current password before **Update now** and **Repair current version**; **Check for updates** remains password-free.
- Redesigned Information → About Moon Cheese using the official artwork, first-person creator biography, and grouped, responsive website/social/music/support links with local icons.
- Corrected Help descriptions of the already-operational update system.
- Preserved the latest-open / older-collapsed in-app Version History display and all historical entries.
- Kept the installation archive clean of development tests, reports, upload instructions and unused original artwork.
- GitHub upgrade to v0.9.9.5.3 and the new About page were confirmed on a physical Raspberry Pi. Incorrect-password rejection was user-confirmed; correct-password Repair awaits a discoverable stable release.

## v0.9.9.5.2 — 7 November 2026 (development prerelease)

- Added private GitHub prerelease testing support with separately stored, restricted credentials.
- Improved privileged archive-extraction safety and permissions.
- **Confirmed on Raspberry Pi:** real private GitHub upgrade from v0.9.9.5.1 to v0.9.9.5.2, Check for updates, and Repair current version.

## v0.9.9.5.1 — November 2026 (development prerelease)

- Kept Software updates and System power as separately visible System Health panels.
- Reduced the installation archive by excluding developer-only files and unused oversized artwork.
- Retained internal file checksums.

## v0.9.9.5 — November 2026 (development prerelease)

- Fixed Wi-Fi selection changes being reset by automatic status polling.
- Corrected fullscreen investigation for detection videos, scheduled videos and time-lapses.
- Added official Moon Cheese icon assets, Home Screen/web-app support and the About page.
- Introduced GitHub stable-release checking and controlled update/repair infrastructure.
- Expanded installer hardware-capability checks; non-Pi-4 hardware remains experimental pending testing.

## v0.9.9.4.13 — 31 October 2026 (development prerelease)

- Improved Cloudflare connector package installation, handling of HTTP 403 retrieval failures, and managed Tunnel cleanup.
- Improved Cloudflare Tunnel errors and Help navigation.

## Earlier development

Earlier releases established camera monitoring, video/photograph capture, Scheduled Video, Time-lapse Studio, observation investigations, Storage Management, administrator accounts, notifications, NPM/Cloudflare integration and safe networking controls. See `VERSION_HISTORY.md` inside the corresponding full installation packages for the complete original chronology.

**Reminder:** A development prerelease is not the first stable v1.0 release.
