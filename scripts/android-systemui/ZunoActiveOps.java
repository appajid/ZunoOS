package com.android.systemui.appops;

import android.app.AppOpsManager;
import java.util.Collections;
import java.util.List;

/** A fresh device can legitimately have no recorded operations. */
public final class ZunoActiveOps {
    private ZunoActiveOps() {}

    public static List<?> getPackagesForOps(AppOpsManager manager, int[] ops) {
        List<?> packages = manager.getPackagesForOps(ops);
        return packages == null ? Collections.emptyList() : packages;
    }
}
