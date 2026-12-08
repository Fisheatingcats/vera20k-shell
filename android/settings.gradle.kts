// Gradle root for the Android shell. The engine (YuriPlanet/vera20k) is a
// separate checkout: its Rust libraries are built there by cargo-ndk
// (scripts/build-native.sh) into vera-activity/src/main/jniLibs, and Gradle
// reads the version (Cargo.toml) and the bundled map and terrain (data/) from it.
// Gradle only packages them.
pluginManagement {
    repositories {
        google()
        System.getenv("VERA20K_CI_MAVEN_CENTRAL")?.let { maven(it) }
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        System.getenv("VERA20K_CI_MAVEN_CENTRAL")?.let { maven(it) }
        mavenCentral()
    }
}

rootProject.name = "vera20k"

// The engine checkout: -PveraEngineDir, else VERA_ENGINE_DIR, else vera20k/
// beside this repository. A relative path is taken from this directory.
val veraEngineDir: File = (providers.gradleProperty("veraEngineDir").orNull
    ?: providers.environmentVariable("VERA_ENGINE_DIR").orNull)
    ?.let { File(it).let { dir -> if (dir.isAbsolute) dir else settingsDir.resolve(dir) } }
    ?.canonicalFile
    ?: settingsDir.resolve("../../vera20k").canonicalFile
require(veraEngineDir.resolve("android/lib_main/Cargo.toml").isFile) {
    "$veraEngineDir is not a vera20k engine checkout: set VERA_ENGINE_DIR or -PveraEngineDir"
}
gradle.extra["veraEngineDir"] = veraEngineDir

include(":vera-activity")
include(":app")
