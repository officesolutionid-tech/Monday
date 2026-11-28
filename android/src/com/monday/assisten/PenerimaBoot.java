package com.monday.assisten;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Menjadwalkan ulang pekerja latar setelah perangkat dinyalakan. */
public class PenerimaBoot extends BroadcastReceiver {
    @Override
    public void onReceive(Context konteks, Intent maksud) {
        if (maksud != null && Intent.ACTION_BOOT_COMPLETED.equals(maksud.getAction())) {
            MainActivity.jadwalkanLatar(konteks);
        }
    }
}
