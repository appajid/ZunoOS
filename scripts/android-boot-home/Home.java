package org.zunoos.qemu.home;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.os.UserManager;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.Toast;

/** A direct-boot Home for desktop containers. The system launcher stays accessible. */
public final class Home extends Activity implements View.OnClickListener {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Button apps = new Button(this);
        apps.setText("Open Android apps");
        apps.setOnClickListener(this);
        FrameLayout layout = new FrameLayout(this);
        layout.addView(apps, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        setContentView(layout);
    }

    @Override public void onClick(View button) {
        if (!getSystemService(UserManager.class).isUserUnlocked()) {
            Toast.makeText(this, "Unlock to open apps", Toast.LENGTH_SHORT).show();
            return;
        }
        Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
                .setPackage("com.android.launcher3").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try {
            startActivity(home);
        } catch (ActivityNotFoundException error) {
            Toast.makeText(this, "Android launcher unavailable", Toast.LENGTH_SHORT).show();
        }
    }
}
