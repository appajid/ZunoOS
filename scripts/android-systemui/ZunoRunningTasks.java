package com.android.quickstep;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class ZunoRunningTasks {
    private ZunoRunningTasks() {}

    public static <T> List<T> asList(T[] tasks) {
        return tasks == null ? Collections.emptyList() : Arrays.asList(tasks);
    }
}
