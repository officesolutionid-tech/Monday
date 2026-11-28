package com.monday.assisten;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.job.JobParameters;
import android.app.job.JobService;
import android.content.SharedPreferences;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.atomic.AtomicBoolean;

import org.json.JSONObject;

/** Pekerja latar: cek status server tiap 15 menit, online maupun offline. */
public class LayananLatar extends JobService {
    private final AtomicBoolean selesai = new AtomicBoolean(true);

    private void selesai(JobParameters params) {
        if (selesai.compareAndSet(false, true)) jobFinished(params, false);
    }

    @Override
    public boolean onStartJob(final JobParameters params) {
        selesai.set(false);
        final SharedPreferences prefs = getSharedPreferences("monday", MODE_PRIVATE);
        final String server = prefs.getString("server", "");
        final String token = prefs.getString("token", "");

        if (server.isEmpty()) {
            prefs.edit().putString("latar_status", "Belum ada server; buka halaman pairing.").apply();
            selesai(params);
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
                if (status.contains("perlu dipasangkan")
                        || status.matches(".*antrean [1-9][0-9]*.*")) {
                    beriTahu(status);
                }
                selesai(params);
            }
        }, "monday-latar-apk").start();
        return true;
    }

    /** Notifikasi ringan hanya untuk kondisi yang perlu tindakan pengguna. */
    private void beriTahu(String status) {
        try {
            Notification pemberitahuan = new Notification.Builder(this)
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("Monday · latar")
                    .setContentText(status)
                    .setAutoCancel(true)
                    .setOnlyAlertOnce(true)
                    .build();
            NotificationManager pengelola =
                    (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
            if (pengelola != null) pengelola.notify(1002, pemberitahuan);
        } catch (Exception ignored) {
            // Notifikasi bukan bagian kritis dari pekerja latar.
        }
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        selesai.set(true);
        return true;
    }
}
