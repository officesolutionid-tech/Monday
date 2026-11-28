package com.monday.assisten;

import android.app.Activity;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

/** Monday untuk Android — WebGL + pairing + latar belakang untuk server Monday. */
public class MainActivity extends Activity {
    private static final String DEFAULT = "http://127.0.0.1:8765/";
    private static final String OFFLINE = "file:///android_asset/offline.html";
    private WebView web;
    private SharedPreferences prefs;
    private String server = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("monday", MODE_PRIVATE);
        server = prefs.getString("server", "");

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
            public void onReceivedError(WebView tampilan, int kode, String keterangan, String url) {
                if (url != null && ((!server.isEmpty() && url.startsWith(server)) || url.equals(OFFLINE))) {
                    tampilan.loadUrl(OFFLINE);
                }
            }

            @Override
            public void onPageFinished(WebView tampilan, String url) {
                // Token tidak pernah ditaruh di URL. Suntik ke localStorage
                // setelah halaman dimuat, lalu muat ulang sekali bila berubah.
                String token = prefs.getString("token", "");
                if (token.isEmpty() || url == null || !url.startsWith(server)) return;
                String aman = JSONObject.quote(token);
                tampilan.evaluateJavascript(
                    "(function(){var t=" + aman + ";"
                    + "if(localStorage.getItem('monday_token')!==t){"
                    + "localStorage.setItem('monday_token',t);location.reload();}})();", null);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView tampilan, String url) {
                if (url == null) return true;
                return !(url.startsWith(OFFLINE) || (!server.isEmpty() && url.startsWith(server)));
            }
        });

        if (server.isEmpty()) {
            web.loadUrl(OFFLINE);
        } else {
            bukaServer();
        }
        jadwalkanLatar(this);
    }

    private void bukaServer() {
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
            if (url == null || url.trim().isEmpty()) return;
            server = url.trim().replaceAll("/+$", "");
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
            server = "";
            prefs.edit().remove("server").remove("token").apply();
            runOnUiThread(new Runnable() {
                @Override public void run() { web.loadUrl(OFFLINE); }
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
        public String getToken() { return prefs.getString("token", ""); }

        @JavascriptInterface
        public String statusLatar() {
            return prefs.getString("latar_status", "Belum ada status latar.");
        }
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
