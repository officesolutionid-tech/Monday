package com.monday.assisten;

import android.app.job.JobParameters;
import android.app.job.JobService;
import android.content.SharedPreferences;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;

import org.json.JSONObject;

/** Pekerja latar: cek status server tiap 15 menit, online maupun offline. */
public class LayananLatar extends JobService {

    @Override
    public boolean onStartJob(final JobParameters params) {
        final SharedPreferences prefs = getSharedPreferences("monday", MODE_PRIVATE);
        final String server = prefs.getString("server", "");
        final String token = prefs.getString("token", "");

        if (server.isEmpty()) {
            prefs.edit().putString("latar_status", "Belum ada server; buka halaman pairing.").apply();
            jobFinished(params, false);
            return false;
        }

        new Thread(new Runnable() {
            @Override public void run() {
                String status;
                try {
                    URL target = new URL(server.replaceAll("/+$", "") + "/api/latar");
                    HttpURLConnection koneksi = (HttpURLConnection) target.openConnection();
                    koneksi.setRequestMethod("GET");
                    koneksi.setConnectTimeout(5000);
                    koneksi.setReadTimeout(5000);
                    if (!token.isEmpty()) {
                        koneksi.setRequestProperty("X-Monday-Token", token);
                    }
                    int kode = koneksi.getResponseCode();
                    InputStream aliran = kode < 400 ? koneksi.getInputStream() : koneksi.getErrorStream();
                    String isi = "";
                    if (aliran != null) {
                        BufferedReader pembaca = new BufferedReader(new InputStreamReader(aliran, "UTF-8"));
                        isi = pembaca.readLine();
                        pembaca.close();
                    }
                    if (kode == 200) {
                        try {
                            JSONObject data = new JSONObject(isi);
                            status = "online · latar "
                                    + (data.optBoolean("aktif") ? "aktif" : "mati")
                                    + " · antrean " + data.optInt("antrean", 0);
                        } catch (Exception salahJSON) {
                            status = "online · " + isi.substring(0, Math.min(isi.length(), 80));
                        }
                    } else if (kode == 401) {
                        status = "perangkat perlu dipasangkan ulang";
                    } else {
                        status = "server merespons " + kode;
                    }
                    koneksi.disconnect();
                } catch (Exception e) {
                    status = "offline · " + e.getClass().getSimpleName();
                }
                prefs.edit()
                     .putString("latar_status", status)
                     .putLong("latar_waktu", System.currentTimeMillis())
                     .apply();
                jobFinished(params, false);
            }
        }, "monday-latar-apk").start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }
}
