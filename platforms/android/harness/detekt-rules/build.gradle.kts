// The harness's own Detekt rules. An app reaches this folder through its harness/detekt-rules link and turns it on with:
//   settings.gradle.kts:   include(":detekt-rules"); project(":detekt-rules").projectDir = file("harness/detekt-rules")
//   app/build.gradle.kts:  detektPlugins(project(":detekt-rules")), with detekt { buildUponDefaultConfig = true }
plugins {
    id("org.jetbrains.kotlin.jvm")
}

// Keep build output in the app: this folder belongs to the shared harness.
layout.buildDirectory = rootProject.layout.buildDirectory.dir("detekt-rules")

kotlin {
    compilerOptions { jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17 }
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

val detektVersion = "1.23.7"

dependencies {
    compileOnly("io.gitlab.arturbosch.detekt:detekt-api:$detektVersion")
    testImplementation("io.gitlab.arturbosch.detekt:detekt-test:$detektVersion")
    testImplementation("junit:junit:4.13.2")
}
