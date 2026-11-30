# Android 17 applicability review for Neurhome

Source: the local doc snapshots in this directory (fetched 2026-11-30).
Everything below is scoped to *this* app: package `ovh.litapp.neurhome3`,
`compileSdk`/`targetSdk` 37, `minSdk` 34, a HOME-category launcher.

**Read this first:** the app already targets API 37, so *every* "apps targeting 17+"
behaviour change is live on any device running Android 17 — they are not future work.
The two "all apps" changes (app memory limits, IME visibility after rotation) apply to
every app on Android 17 regardless of `targetSdk`.

## 1. Affected, with work to do

### 1.1 Orientation and resizability restrictions are ignored (largest item)

`07-changes-ff-restrictions-ignored.md`, `04-behavior-changes-17.md` → *Device form factors*.

At `sw >= 600dp` the platform ignores `android:screenOrientation`, `android:resizeableActivity`,
`minAspectRatio`, `maxAspectRatio` and `setRequestedOrientation()`, and the Android 16
opt-out is gone in API 37. The app declares `android:screenOrientation="portrait"`
(`app/src/main/AndroidManifest.xml:40`) and has no width-aware layout at all — the only
`BoxWithConstraints` in the tree is the label measurer in
`ui/components/FitOrScrollLabel.kt`. Consequences on a tablet, an unfolded foldable, a
desktop window or a connected display:

- the window is landscape or arbitrarily shaped, and every screen keeps its phone layout:
  single-column rows stretched to window width, a full-width `CategoryPager` page, a
  clock/weather pager spanning the whole display;
- rotation/config changes now happen on those devices, and the activity is recreated
  (no `android:configChanges`). In-progress UI state that lives in `remember` is lost:
  `ui/components/ApplicationItem.kt:228,229` (edited tag set of the expanded detail row)
  and `:331-333` (alias draft + dirty flag). Collapsing or rotating the window mid-edit
  silently discards the edit, which today cannot happen because the app is portrait-locked
  on every device it runs on.

Recommended:

1. Drop `screenOrientation="portrait"` rather than fighting the platform, then make the
   layout adaptive: a `NavigationRail`/two-pane categories+content at `sw >= 600dp`, or at
   minimum a max content width so rows stay readable. `androidx.window` /
   `material3-window-size-class` are not dependencies today.
2. Move the editor state off `remember` (hoist it into the existing ViewModel, or use
   `rememberSaveable` with the row key as input) so an activity recreation no longer
   discards an edit.
3. Test with a 600dp+ emulator *and* with the `UNIVERSAL_RESIZABLE_BY_DEFAULT` compat flag
   (`adb shell am compat enable UNIVERSAL_RESIZABLE_BY_DEFAULT <pkg>`), which is exactly the
   behaviour the platform applies. The existing CI emulator is 320x640 at mdpi, so this is
   invisible there.

### 1.2 App memory limits and stricter runtime enforcement

`05-behavior-changes-all.md` → *App memory limits*; `03-features.md` → *ProfilingManager*.

Android 17 imposes per-app memory limits derived from total device RAM and is more rigorous
about enforcing them; exceeding them ends the process, surfacing as `REASON_OTHER` with a
description containing `MemoryLimiter:AnonSwap` in `ApplicationExitInfo`. A launcher is the
worst-case shape for this: a long-lived, always-resident HOME process holding every icon.

Current retention (all process-wide, none released under pressure — there is no
`onTrimMemory`/`ComponentCallbacks2` in the app):

| Cache | Bound | Notes |
| --- | --- | --- |
| `LauncherAppsSource.kt:38` launcher icons | 256 `Drawable` | `getBadgedIcon(0)` at display density, eagerly filled for every installed app in `allApps` |
| `HomeRankingCoordinator.kt:107` resolved home rows | 256 | same LRU class |
| `data/ContactPhotos.kt:33` thumbnails | 64 @ 128px | bounded, but ARGB_8888 |
| `ui/components/dicebear/ContactAvatars.kt:25` avatar scenes | 64 | small, immutable |

256 launcher icons at ~150 KB each is in the 30-40 MB range before Compose's own heap, and
the cache is sized in *entries*, not bytes, so the number is invisible in code review.

Recommended:

1. Implement `ComponentCallbacks2.onTrimMemory` (or `onLowMemory`) in `NeurhomeApplication`
   and drop the icon/photo caches at `TRIM_MEMORY_RUNNING_LOW` and below; reloading is cheap
   and off the main thread already.
2. Size the icon cache in bytes, and/or decode icons at the row's rendered size instead of
   `getBadgedIcon(0)` (a `Bitmap`-backed icon at 48dp is enough for every list, with the
   larger painter used only where the row is actually bigger).
3. Measure before/after: `adb shell am memory-limiter status`, plus
   `adb shell dumpsys meminfo <pkg>` after a long Home session.
4. Register `ProfilingManager` `TRIGGER_TYPE_ANOMALY` in the debug build so a limit hit
   yields a heap dump instead of just a kill (`03-features.md` has the snippet).

### 1.3 IME visibility is no longer restored after a configuration change (all apps)

`05-behavior-changes-all.md` → *Restoring default IME visibility after rotation*.

The manifest sets `android:windowSoftInputMode="adjustResize"`
(`AndroidManifest.xml:42`), not `stateAlwaysVisible`, and nothing re-requests the IME after
an activity recreation. Two text fields open the IME: the tag-name field in
`ui/categories/CategoryPager.kt:224` and the alias editor in `ui/components/ApplicationItem.kt:350`.
Today rotation is impossible in practice (portrait lock), but after 1.1 lands — or on a
600dp+ device right now — rotating with the IME open closes it and the user has to tap the
field again.

Recommended: in the two editors, re-request focus and the
`LocalSoftwareKeyboardController` on first composition when the saved state says the field
was focused (`rememberSaveable` a `wasFocused` flag; `aliasWasFocused` at
`ApplicationItem.kt:333` is already the same idea for a different purpose), or set
`stateAlwaysVisible` if a keyboard that appears eagerly on those screens is acceptable.

## 2. New APIs worth adopting

### 2.1 `ProfilingManager` cold-start and anomaly triggers → the missing baseline profile

`03-features.md` → *New ProfilingManager triggers*.

`baselineprofile/README.md` records that no `src/main/baseline-prof.txt` is committed, so
"cold start and the first frame of the Compose Home are still unoptimised". The new
`TRIGGER_TYPE_COLD_START` (call-stack sample + system trace on a cold start) and
`TRIGGER_TYPE_ANOMALY` give field data on exactly the journey a baseline profile optimises,
from real devices and real installs, without the macrobenchmark apparatus. Concretely:
register the cold-start trigger in the dev flavour, upload the trace where the project can
read it, and use it to decide which entry points are worth recording a profile for — and to
prove the profile helped once one exists.

### 2.2 The contacts picker as a permission-free contact scope

`09-features-contact-picker.md`.

The app's contact scope is one tri-state setting (`ContactCandidates.NONE|STARRED|ALL`)
backed by a full `ContactsContract.CommonDataKinds.Phone` read that is only performed when
`READ_CONTACTS` is granted (`NeurhomeRepository.kt:158`). A launcher genuinely wants the
whole address book, so the picker is not a replacement for `ALL`. It is a good fit for the
gap between `NONE` and `STARRED`: "use only these contacts" via
`ContactsPickerSessionContract.ACTION_PICK_CONTACTS` (multi-select, phone
`CONTENT_ITEM_TYPE`, session URI queried like `ContactsContract.Data`), which gives a user
who refuses `READ_CONTACTS` a working call-search with five hand-picked numbers instead of
none. It also exercises the existing row model: the picker returns numbers and names, which
is what `ContactsDAO.getContacts` already builds rows from.

Note the picker is API 37+ only; `minSdk` is 34, so it has to sit behind a version check with
the current flow as the fallback.

### 2.3 PQC hybrid APK signing in the release pipeline

`03-features.md` → *PQC APK Signing*.

`build.yml` already signs with explicit `zipalign`/`apksigner` from the newest installed
build-tools (37.x today), so the tool side is available. Two caveats before doing it: a
hybrid identity requires a **new** classical key (the old one cannot be reused), which breaks
update continuity for everyone who installed a release from GitHub — `versionCode` alone will
not let them upgrade — and the signing scheme is only read by Android 17+. Treat this as a
deliberate migration (announce a reinstall, or adopt Play App Signing and let it rotate), not
a checkbox.

### 2.4 Handoff (low value here)

`03-features.md` → *Handoff*. Handoff is per-activity (`setHandoffEnabled`) and the receiving
side surfaces it through the system launcher/taskbar. There is no documented integration for
a third-party HOME app, so the reachable benefit for Neurhome is limited to its own
activities being continuable elsewhere. Not worth code until the receiving side is
documented.

### 2.5 Content Capture, if the app ever wants to opt out

`04-behavior-changes-17.md` → *Deprecation of setContentCaptureEnabled*. The app never calls
it, so nothing breaks. Worth knowing because Content Capture is on by default and this app
displays the current Wi-Fi SSID and location-derived weather on Home: if that should stop
being readable by on-device AI, the only lever is
`WindowManager.LayoutParams.FLAG_SECURE`, not the deprecated setter.

## 3. Verified non-issues (recorded so they are not re-investigated)

| Documented change | Why it does not apply |
| --- | --- |
| Background audio hardening (`04`, `06`) | No audio APIs at all: no `AudioManager`, `SoundPool`, `ToneGenerator` or `MediaPlayer`; the keypad is silent, feedback is `VIBRATE`/haptics. |
| RemoteViews widget memory limit (`04`) | No `AppWidgetProvider`, no Glance, no `RemoteViews`. |
| Lock-free `MessageQueue` (`04`, `08`) | No reflection into `MessageQueue`; no private-field access in main code. |
| Static final fields unmodifiable (`04`) | Only reflective *reads* of `INSTANCE` in `NavigatorTest.kt:22`; no writes, no JNI field setters. |
| Safer native DCL (`04`) | No `System.load`/`System.loadLibrary` anywhere. |
| CP2 PII columns + strict SQL (`04`) | `ContactsDAO.getContacts` selects `CommonDataKinds.Phone.*` and never `ACCOUNT_NAME`/`ACCOUNT_TYPE`/`ACCOUNT_TYPE_AND_DATA_SET`; the read is gated on `READ_CONTACTS` (`NeurhomeRepository.kt:158`), and its only selection is the simple `STARRED='1'`. |
| Restrict implicit URI grants (`05`) | The one `ACTION_SEND` (database export, `DatabaseExporter.kt`) already sets `FLAG_GRANT_READ_URI_PERMISSION`; nothing sends `ACTION_IMAGE_CAPTURE`. |
| `usesClearTraffic` deprecation (`05`) | No cleartext host anywhere; Ktor talks to HTTPS endpoints only. |
| Per-app keystore limits (`05`) | No `AndroidKeyStore`/`Keystore`/`EncryptedSharedPreferences` use. |
| Local network permission (`04`) | No LAN sockets or device discovery; reading the Wi-Fi SSID is not local-network access. |
| SMS OTP protection (`04`, `05`) | No SMS read; no OTP handling. |
| Bluetooth RFCOMM / re-pairing (`04`, `05`) | No Bluetooth APIs. |
| Touchpad relative events (`05`) | No `requestPointerCapture`. |
| Global Meta+Back/F1 shortcuts (`05`) | No hardware key handling (`onKeyEvent`/`onPreviewKeyDown` absent), so nothing is overridden. |
| WebView UA reduction, assistant volume, MetricStyle, Live Update, UWB, satellite, WebGPU, NPU flag, JobDebugInfo, notification custom-view memory, AAPM plumbing | Features the app does not use: no WebView, no assistant media, no notifications, no jobs (retention runs from `NeurhomeApplication`), no NPU. |

## 4. Suggested order

1. Adaptive/large-screen (1.1) — the platform is already doing this to the app.
2. Memory (1.2) — a HOME process that is never trimmed is the profile the new limits single
   out.
3. IME restore (1.3) — small, and only observable once 1.1 lands.
4. Cold-start/anomaly profiling (2.1) — turns the missing baseline profile into a data
   decision.
5. Contacts picker scope (2.2) — optional product work.
6. PQC signing (2.3) — a planned migration with a user-visible cost, not a bump.
