package com.monday.assisten;

import android.app.Activity;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

/** Monday untuk Android — WebGL + pairing + latar belakang untuk server Monday. */
public class MainActivity extends Activity {
    private static final String OFFLINE = "file:///android_asset/offline.html";
    private WebView web;
    private SharedPreferences prefs;
    private String server = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("monday", MODE_PRIVATE);
        server = prefs.getString("server", "");
        if (!alamatSah(server)) server = "";

        web = new WebView(this);
        setContentView(web);

        WebSettings pengaturan = web.getSettings();
        pengaturan.setJavaScriptEnabled(true);
        pengaturan.setDomStorageEnabled(true);
        pengaturan.setLoadWithOverviewMode(true);
        pengaturan.setUseWideViewPort(true);
        pengaturan.setMediaPlaybackRequiresUserGesture(false);
        pengaturan.setJavaScriptCanOpenWindowsAutomatically(false);

        web.setWebChromeClient(new WebChromeClient());
        web.addJavascriptInterface(new Jembatan(), "Monday");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(
                    WebView tampilan, WebResourceRequest request, WebResourceError error) {
                if (request != null && request.isForMainFrame()
                        && !OFFLINE.equals(tampilan.getUrl())) {
                    tampilan.loadUrl(OFFLINE);
                }
            }

            @Override
            public void onReceivedError(
                    WebView tampilan, int kode, String keterangan, String url) {
                if (url != null && samaServer(url, server)
                        && !OFFLINE.equals(tampilan.getUrl())) {
                    tampilan.loadUrl(OFFLINE);
                }
            }

            @Override
            public void onReceivedHttpError(
                    WebView tampilan, WebResourceRequest request, WebResourceResponse response) {
                if (request == null || !request.isForMainFrame() || response == null) return;
                if (response.getStatusCode() == 401) {
                    prefs.edit().remove("token").apply();
                    tampilan.loadUrl(OFFLINE);
                }
            }

            @Override
            public void onPageFinished(WebView tampilan, String url) {
                // Token tidak pernah ditaruh di URL. Suntik hanya ke origin server
                // yang sah, dan hanya bila nilainya berubah (maksimal satu reload).
                String token = prefs.getString("token", "");
                if (token.isEmpty() || !samaServer(url, server)) return;
                String aman = JSONObject.quote(token);
                tampilan.evaluateJavascript(
                    "(function(){var t=" + aman + ";"
                    + "if(localStorage.getItem('monday_token')!==t){"
                    + "localStorage.setItem('monday_token',t);location.reload();}})();", null);
            }

            @Override
            public boolean shouldOverrideUrlLoading(
                    WebView tampilan, WebResourceRequest request) {
                if (request == null || request.getUrl() == null) return true;
                return shouldOverrideUrlLoading(tampilan, request.getUrl().toString());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView tampilan, String url) {
                if (url == null) return true;
                if (url.equals(OFFLINE) || samaServer(url, server)) return false;
                Uri uri = Uri.parse(url);
                String skema = uri.getScheme();
                if (skema != null && (skema.equalsIgnoreCase("tel")
                        || skema.equalsIgnoreCase("mailto")
                        || skema.equalsIgnoreCase("sms")
                        || skema.equalsIgnoreCase("geo"))) {
                    try {
                        startActivity(Intent.createChooser(
                            new Intent(Intent.ACTION_VIEW, uri), "Buka dengan"));
                    } catch (Exception ignored) {
                        // Tidak ada aplikasi pengelola tautan ini.
                    }
                }
                return true;
            }
        });

        if (server.isEmpty()) {
            web.loadUrl(OFFLINE);
        } else {
            bukaServer();
        }
        jadwalkanLatar(this);
    }

    /** Hanya http/https dengan host yang jelas yang diterima sebagai server. */
    private static boolean alamatSah(String url) {
        if (url == null || url.trim().isEmpty()) return false;
        try {
            Uri uri = Uri.parse(url.trim());
            String skema = uri.getScheme();
            return skema != null
                    && (skema.equalsIgnoreCase("http") || skema.equalsIgnoreCase("https"))
                    && uri.getHost() != null
                    && !uri.getHost().isEmpty();
        } catch (Exception e) {
            return false;
        }
    }

    /** Bandingkan scheme + host + port, bukan prefix (cegah host lookupalice.com). */
    private static boolean samaServer(String url, String server) {
        if (!alamatSah(url) || !alamatSah(server)) return false;
        Uri a = Uri.parse(url);
        Uri b = Uri.parse(server);
        return a.getScheme().equalsIgnoreCase(b.getScheme())
                && a.getHost().equalsIgnoreCase(b.getHost())
                && a.getPort() == b.getPort();
    }

    private void bukaServer() {
        if (server.isEmpty()) {
            web.loadUrl(OFFLINE);
            return;
        }
        String alamat = server.endsWith("/") ? server : server + "/";
        web.loadUrl(alamat);
    }

    /** Dipanggil saat aplikasi dibuka dan setelah reboot oleh PenerimaBoot. */
    public static void jadwalkanLatar(Context konteks) {
        if (konteks == null) return;
        try {
            JobScheduler penjadwal =
                    (JobScheduler) konteks.getSystemService(Context.JOB_SCHEDULER_SERVICE);
            if (penjadwal == null) return;
            JobInfo pekerjaan = new JobInfo.Builder(1001,
                    new ComponentName(konteks, LayananLatar.class))
                    .setPeriodic(15 * 60 * 1000L)
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_NONE)
                    .setPersisted(true)
                    .build();
            penjadwal.cancel(1001);
            penjadwal.schedule(pekerjaan);
        } catch (Exception ignored) {
            // Beberapa ROM membatasi JobScheduler; aplikasi tetap bisa dipakai manual.
        }
    }

    /** Fungsi yang dipanggil JavaScript di halaman antarmuka. */
    public class Jembatan {
        @JavascriptInterface
        public void simpanKoneksi(String url, String token) {
            String bersih = url == null ? "" : url.trim().replaceAll("/+$", "");
            if (!alamatSah(bersih)) return;
            server = bersih;
            prefs.edit()
                 .putString("server", server)
                 .putString("token", token == null ? "" : token.trim())
                 .apply();
        }

        @JavascriptInterface
        public void buka() {
            runOnUiThread(new Runnable() {
                @Override public void run() { bukaServer(); }
            });
        }

        @JavascriptInterface
        public void putus() {
            final String lama = server;
            server = "";
            prefs.edit().remove("server").remove("token").apply();
            runOnUiThread(new Runnable() {
                @Override public void run() {
                    if (!lama.isEmpty()) {
                        web.evaluateJavascript(
                            "try{localStorage.removeItem('monday_token')}catch(e){}", null);
                    }
                    web.clearCache(true);
                    web.loadUrl(OFFLINE);
                }
            });
        }

        @JavascriptInterface
        public void retry() {
            runOnUiThread(new Runnable() {
                @Override public void run() {
                    if (server.isEmpty()) web.loadUrl(OFFLINE); else bukaServer();
                }
            });
        }

        @JavascriptInterface
        public String getServer() { return server; }

        @JavascriptInterface
        public String statusLatar() {
            return prefs.getString("latar_status", "Belum ada status latar.");
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (web != null) web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
