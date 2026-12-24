package org.aos;

import android.app.Activity;
import android.content.DialogInterface;
import android.hardware.biometrics.BiometricPrompt;
import android.os.CancellationSignal;
import java.util.concurrent.Executor;

/** Shows Android's own fingerprint prompt. Python reads state: 0 waiting, 1 matched, -1 cancelled or failed. */
public class Biometric {
    public static volatile int state = 0;
    public static volatile String message = "";

    public static void start(final Activity activity) {
        state = 0;
        message = "";
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                try {
                    Executor executor = activity.getMainExecutor();
                    BiometricPrompt prompt = new BiometricPrompt.Builder(activity)
                            .setTitle("Unlock AOS")
                            .setSubtitle("Touch the fingerprint sensor")
                            .setNegativeButton("Use AOS code", executor, new DialogInterface.OnClickListener() {
                                @Override
                                public void onClick(DialogInterface dialog, int which) {
                                    state = -1;
                                }
                            })
                            .build();
                    prompt.authenticate(new CancellationSignal(), executor,
                            new BiometricPrompt.AuthenticationCallback() {
                                @Override
                                public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result) {
                                    state = 1;
                                }

                                @Override
                                public void onAuthenticationError(int code, CharSequence text) {
                                    message = text.toString();
                                    state = -1;
                                }
                            });
                } catch (Exception error) {
                    message = String.valueOf(error.getMessage());
                    state = -1;
                }
            }
        });
    }
}
