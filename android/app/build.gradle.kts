import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val network = Properties().apply {
    rootProject.file("local.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}
fun address(key: String, fallback: String): String {
    val ip = (providers.gradleProperty(key).orNull ?: network.getProperty(key, fallback)).trim()
    require(ip.split('.').size == 4 && ip.split('.').all { it.toIntOrNull() in 0..255 }) { "IPv4 incorrecta: $key" }
    return "\"$ip\""
}

android {
    namespace = "com.example.catface"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.catface"
        minSdk = 21
        targetSdk = 34
        versionCode = 26
        versionName = "2.10.4-bilingual"
        buildConfigField("String", "PC_IP", address("bobik.pc", "192.168.0.42"))
        val port = providers.gradleProperty("bobik.port").orElse("8767").get().toInt()
        require(port in 1024..65535)
        buildConfigField("int", "PC_PORT", port.toString())
        buildConfigField("String", "CAR_IP", address("bobik.car", "192.168.4.1"))
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_1_8
        targetCompatibility = JavaVersion.VERSION_1_8
    }

    kotlinOptions {
        jvmTarget = "1.8"
    }

    buildFeatures {
        buildConfig = true
        viewBinding = true
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.12.0")
    implementation("androidx.appcompat:appcompat:1.6.1")
    implementation("com.google.android.material:material:1.11.0")
    implementation("org.jetbrains.kotlin:kotlin-stdlib:1.9.22")
    implementation("org.java-websocket:Java-WebSocket:1.5.3")
}
