#!/usr/bin/env bash
# Bangun APK Monday dari sumber Java tanpa Gradle.
# Butuh: aapt, javac, (dx atau d8), zip, zipalign, apksigner, android.jar.
set -euo pipefail
cd "$(dirname "$0")"

cari() { command -v "$1" 2>/dev/null || true; }
AAPT="${AAPT:-$(cari aapt)}"
DX="${DX:-$(cari dx)}"
DX="${DX:-$(cari dalvik-exchange)}"
D8="${D8:-$(cari d8)}"
ZIPALIGN="${ZIPALIGN:-$(cari zipalign)}"
APKSIGNER="${APKSIGNER:-$(cari apksigner)}"
KEYTOOL="${KEYTOOL:-$(cari keytool)}"
JAVAC="${JAVAC:-$(cari javac)}"

ANDROID_JAR="${ANDROID_JAR:-}"
if [[ -z ${ANDROID_JAR} ]]; then
	ANDROID_JAR="$(
		find "$(dirname "$0")/sdk" /usr/share/java \
			/usr/lib/android-sdk/platforms /opt/android-sdk/platforms \
			-maxdepth 3 -type f -name 'android*.jar' -print 2>/dev/null | head -1 || true
	)"
fi

kurang=()
[[ -n ${AAPT} ]] || kurang+=(aapt)
[[ -n ${JAVAC} ]] || kurang+=(javac)
{ [[ -n ${DX} ]] || [[ -n ${D8} ]]; } || kurang+=(dx/atau/d8)
[[ -n ${ZIPALIGN} ]] || kurang+=(zipalign)
[[ -n ${APKSIGNER} ]] || kurang+=(apksigner)
[[ -n ${KEYTOOL} ]] || kurang+=(keytool)
[[ -n ${ANDROID_JAR} ]] || kurang+=("android.jar")
if [[ ${#kurang[@]} -gt 0 ]]; then
	echo "⚠️ Tool belum ada: ${kurang[*]}"
	echo "Pasang: apt-get install -y android-sdk-build-tools android-sdk-platform-23 dalvik-exchange openjdk-17-jdk-headless"
	exit 1
fi

BANGUN="build"
# Keystore harus hidup di luar folder build yang dihapus tiap kali build,
# kalau tidak identitas tanda tangan APK berubah terus.
KEYSTORE="${KEYSTORE:-$(pwd)/monday.keystore}"
if [[ ! -f ${KEYSTORE} ]] && [[ -f "${BANGUN}/monday.keystore" ]]; then
	mkdir -p "$(dirname "${KEYSTORE}")"
	cp "${BANGUN}/monday.keystore" "${KEYSTORE}"
	echo "   Memindahkan keystore lama ke ${KEYSTORE}"
fi
rm -rf "${BANGUN}"
mkdir -p "${BANGUN}/gen" "${BANGUN}/classes" "${BANGUN}/apk"

echo "1/6 Mengemas manifest, resources & assets…"
"${AAPT}" package -f -m -J "${BANGUN}/gen" -M AndroidManifest.xml -S res -A assets \
	-I "${ANDROID_JAR}" -F "${BANGUN}/base.apk"

echo "2/6 Menyusun Java…"
SUMBER=()
while IFS= read -r f; do SUMBER+=("${f}"); done < <(find src "${BANGUN}/gen" -name '*.java' || true)
"${JAVAC}" -source 8 -target 8 -nowarn -encoding UTF-8 \
	-classpath "${ANDROID_JAR}" -d "${BANGUN}/classes" "${SUMBER[@]}" 2>/dev/null

echo "3/6 Mengubah .class menjadi classes.dex…"
if [[ -n ${DX} ]]; then
	"${DX}" --dex --output="${BANGUN}/classes.dex" "${BANGUN}/classes"
else
	mapfile -t KELAS < <(find "${BANGUN}/classes" -name '*.class' || true)
	"${D8}" --lib "${ANDROID_JAR}" --output "${BANGUN}" "${KELAS[@]}"
fi

echo "4/6 Memasukkan dex ke APK…"
(cd "${BANGUN}" && zip -q -u base.apk classes.dex)

echo "5/6 Merapikan & menandatangani…"
"${ZIPALIGN}" -f 4 "${BANGUN}/base.apk" "${BANGUN}/monday-unsigned.apk"
SANDI="${KEYSTORE_PASS:-monday123}"
if [[ ! -f ${KEYSTORE} ]]; then
	"${KEYTOOL}" -genkeypair -keystore "${KEYSTORE}" -alias monday \
		-keyalg RSA -keysize 2048 -validity 10000 -storepass "${SANDI}" -keypass "${SANDI}" \
		-dname "CN=Monday, OU=Pribadi, O=Monday, L=Indonesia, C=ID" >/dev/null 2>&1
fi
"${APKSIGNER}" sign --min-sdk-version 21 \
	--ks "${KEYSTORE}" --ks-pass "pass:${SANDI}" --key-pass "pass:${SANDI}" \
	--out monday.apk "${BANGUN}/monday-unsigned.apk"

echo "6/6 Memverifikasi…"
"${APKSIGNER}" verify --min-sdk-version 21 monday.apk
ls -lh monday.apk
echo "✅ Selesai: android/monday.apk"
echo "   Pasang: adb install monday.apk  (atau buka file APK di HP)"
