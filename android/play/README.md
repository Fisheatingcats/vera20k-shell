# Google Play preparation

The English [title](en-US/title.txt), [short description](en-US/short_description.txt)
and [full description](en-US/full_description.txt) are drafts for the store.
The public support address is contact@vera20k.org. Keep the game free and make
the requirement for the player's own game files visible before installation.

## Build and update

Use the shell and engine together. The Android importer in this shell requires
the engine's `nativeSelectImportedGame` bridge. The original v0.4.9 engine
predates that bridge. Keep that release paired with its original shell.

- The Android release workflow's optional `include_play` builds an unsigned
  `android-play-unsigned` artifact alongside the usual APK. **The normal APK
  signing and publication steps still run on a release dispatch.** The Play
  check on a pull request uses no release key. Neither path publishes to Play.
- The APK and AAB share `org.vera20k`, the engine revision, release version
  and UTC-derived version code. Use a code above every previous release on
  either channel for each new build. Reuse an uploaded bundle when promoting
  it across Play tracks. Never upload a second build with a used code.
- Before first enrollment, decide whether to entrust the existing APK signing
  identity to [Play App Signing](https://developer.android.com/studio/publish/app-signing).
  To support in-place updates between channels, use the existing app signing
  key and compare the Play app signing certificate with
  [the pinned fingerprint](../release/certificate.sha256). A new Google-generated
  identity would prevent existing APK installs from updating in place.
  Use a separate upload key to sign the AAB with JAR signing. The APK signer
  does not sign bundles. Keep keys out of the build job and repository.
- Coordinate Play review with the matching desktop release. Matching version
  names alone do not ensure online compatibility. Compare the multiplayer
  build value, then play a private match with a released desktop client.

## Local verification

From the repository root, run `android/scripts/build-native.sh` and stage the
release notices as in [android-apk.yml](../../.github/workflows/android-apk.yml).
Set `VERA_ENGINE_DIR` to that same engine checkout. Use the same JDK and SDK
as the [direct APK](../README.md#building). With `STAMP` set to the build's
UTC stamp, `LLVM_NM` the NDK's `llvm-nm` executable and `BUNDLETOOL` the verified
JAR pinned in the workflow, run

```sh
code=$(python3 android/release/apk.py version-code "$STAMP")
version=$(python3 -c 'import os, tomllib; print(tomllib.load(open(os.environ["VERA_ENGINE_DIR"] + "/Cargo.toml", "rb"))["package"]["version"])')
./android/gradlew -p android "-PveraVersionCode=$code" :app:assembleRelease :app:bundlePlay
apk=android/app/build/outputs/apk/release/app-release-unsigned.apk
bundle=android/app/build/outputs/bundle/play/app-play.aab
python3 android/release/apk.py check-unsigned "$apk" --version "$version" --version-code "$code"
python3 android/release/check_play.py "$bundle" --apk "$apk" --nm "$LLVM_NM" --bundletool "$BUNDLETOOL" \
    --version "$version" --version-code "$code"
```

The check compares the native libraries, map, terrain and release notices byte
for byte with the direct APK. It checks the import bridge, package, version, launcher
aliases, 16 KB page configuration and that installs keep every language. Use [bundletool](https://developer.android.com/tools/bundletool)
and an internal Play test to verify the split APKs on a physical device.

To check a bundle from GitHub Actions instead, download `android-play-unsigned`
and `android-unsigned` from the same run. Run the last command on that pair with
the version and versionCode in the bundle's file name.

## Before the first test release

- Confirm rights for the packaged terrain and map, branding and store media.
  Use original VERA20K artwork. Prepare a 512 × 512 icon, 1024 × 500 feature
  graphic and phone screenshots with cleared content. See the [Play asset
  requirements](https://support.google.com/googleplay/android-developer/answer/9866151).
- Arrange a lawful way for [reviewers to exercise the app](https://support.google.com/googleplay/android-developer/answer/9859455).
  Test on a clean phone using the import steps in the
  [full description](en-US/full_description.txt). Confirm the
  reviewer can actually reach a skirmish. Do not send retail files or assume
  reviewers already own the game.
- Audit [Accounts and privacy](https://vera20k.org/help/privacy) and link the
  policy in the app and listing. Check the [Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469)
  against actual guest, account, chat, map, translation, match diagnostics
  and deletion behavior. Test Delete Account in the online menu and the
  [outside-app request](https://support.google.com/googleplay/android-developer/answer/13327111)
  by email. Verify retention and support before declaring compliance.
- Check [user-generated content](https://support.google.com/googleplay/android-developer/answer/9876937)
  terms, moderation, reporting and blocking for chat and shared maps.
  Complete the rating, audience, ads and app access declarations.
- Test a clean Play install, folder and ZIP import, skirmish, save and reload,
  and a Play-delivered update over an older signed APK with each icon preference.
  Check files, settings, saves and replays after the update. Pick a game language
  other than the phone's and check the touch controls follow it. Test both a longer
  online game and reconnect. Record results for the actual candidate.
- For a new personal account, [closed testing](https://support.google.com/googleplay/android-developer/answer/14151465)
  requires at least 12 testers continuously opted in for 14 days before applying
  for production access. Recruit players who have their own compatible files.
